#!/usr/bin/env python3
"""aenderung_foto_tor.py - AENDERUNGS-TOR GEGEN FOTOS: jede Gestaltaenderung zwischen zwei Modellstaenden muss von den Fotos bestaetigt werden
(07.12.2026, Befund TOR124, Nutzer: "Warum wurde es nicht automatisch gefunden? ... Fixe den Fehlersucher. Beweise, dass der Fehlersucher den Fehler
gefunden haette").
Verwandt/Vorlaeufer: tools/abweichungsfinder.py (Motor der Schleife; Bausteine foto_arbeit, rendern, modellkanten, himmel, Kamerawahl - hier
wiederverwendet, nicht dupliziert), tools/abweichung_bilanz.py (Fleck-Abgleich Vorlauf -> Lauf, ungepaart), tools/aenderung_check.py (Vorgaenger von
Hand: Render vorher|nachher|Foto als Bild, ohne Urteil), tools/abweichung_rauschen.py (Nullkontrolle).

WARUM (Ursache TOR124, gemessen 07.12.): Das Vordach der Nord-Galerie wurde in main1207b flach (STL-Dachoberkante 222,3 -> 201,4 mm). Der Finder SAH
es (main1207c Fleck #3 fehlt_kante Nord z 20,2, 46/47 Fotos, Quote 0,98, S 1,416 - weisse Punkte genau auf der gruenen Dachkante im Foto), aber:
  (1) Der Finder ist in der Kette "Hinweis, kein Tor": er misst den Stand gegen die Fotos, nie die AENDERUNG gegen den Vorlauf.
  (2) Seine Gesamtsumme FIEL (47,36 -> 44,14), weil andere Flecken kleiner wurden - ein oertlicher Rueckschritt verschwindet in der Summe.
  (3) Fleck-Abgleich zwischen Laeufen (abweichung_bilanz) ist ungepaart und taugt nicht als Tor: Nullkontrolle (gleiches STL, 5 Fotos weg/getauscht)
      erzeugt NEUE Flecken bis S 4,10 und Anstiege gepaarter Flecken bis +1,85 - groesser als der echte Fall (+1,10). Fleck-Buendelung reagiert
      chaotisch auf den Fotosatz.
  (4) Die Bauteil-Beschriftung nannte ortsteine/eckquader statt Vordach - niemand ordnete den Fleck dem Bauteil zu.
LOESUNG (gepaart, deterministisch): ALTES und NEUES STL mit DERSELBEN Kamera rendern. Nur wo sich das Modell geaendert hat (Treffer oder Tiefe
> TOL_M anders, geweitet um die Kantentoleranz), wird je Modell gezaehlt, was dem Foto widerspricht: Fotokante ohne Modellkante (fehlt), Modellkante
ohne Fotokante (zu viel), Modell im Foto-Himmel (Umriss zu viel). schlechter = Pixel, die NUR beim neuen Modell widersprechen; besser = nur beim
alten. Pixel -> 3D (Modelltiefe) -> Voxel BUENDEL_M; je Voxel stimmt jedes Foto (Laengendifferenz in m > STIMME_M) schlechter/besser.
Region SCHLECHTER: >= MIN_FOTOS Fotos schlecher UND Anteil schlechter / (schlechter + besser) >= QUOTE. Gleiches STL -> keine Aenderungspixel -> nichts
(Rauschen 0 per Konstruktion, Test). Gestalt kommt nie aus diesem Tor: es urteilt nur ueber Aenderungen (GESTALT NUR AUS FOTOKANTEN gilt).
Aufruf:  tools/py seg tools/aenderung_foto_tor.py modelle/<obj>/objekt.json --alt VORLAUF.stl --neu modelle/stl/<obj>_1-87.stl --aus DIR [--kameras 0]
rc 0 = keine Region schlechter, 5 = Region(en) SCHLECHTER (Zeilen 'AENDERUNG SCHLECHTER ...'), 2 = kein Urteil (keine Kameras/STL fehlt).
Ausgabe: DIR/aenderung_foto_tor.json (Regionen, je Foto Laengen), DIR/bilder/rNN.jpg (Foto | alt | neu, rot = schlechter, gruen = besser).
Test: tools/test_aenderung_foto_tor.py. Skill: .claude/skills/fehlersucher-luecke/SKILL.md."""
import os, sys, json, time, argparse
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF
import fotokanten_tor as FK

TOL_M = AF.TOL_M            # B Kantentoleranz (Finder-Lineal, kein eigenes)
BUENDEL_M = AF.BUENDEL_M    # B 3D-Identitaetsradius des Finders = Voxelkante
MIN_FOTOS = AF.MIN_FOTOS    # A Nutzerregel: Befund aus >= 3 Fotos
STIMME_M = TOL_M            # B Laengendifferenz je Foto und Voxel, ab der das Foto abstimmt (= eine Kantentoleranz; darunter Kantenrauschen)
QUOTE = 2.0 / 3.0           # B Zweidrittelmehrheit der abstimmenden Fotos (eine Aenderung, die die Haelfte der Fotos besser sieht, ist kein Rueckschritt)
NETTO_R = 1                 # B oertliche Verrechnung: 1 Voxel (= BUENDEL_M) Nachbarschaft = eine verschobene Kante hebt sich auf (Test Detail-Umbau)
MIN_AENDER_PX = 30          # A weniger geaenderte Pixel je Foto = Vernetzungsrauschen, Foto stimmt nicht ab
# 10.12.2026 M1 GITTER-URSPRUNG (Nullpaar: dieselben Masken von kurz_20261210_065409, nur der Ursprung des Voxelgitters um 1/4 bzw. 1/2 Voxel verschoben:
# Bestenliste-Rot 21-25 Regionen, 809-953 m Kante - der Ursprung ist willkuerlich, das Urteil hing an ihm). Gegenmittel: GEMITTELTE VERSCHOBENE GITTER
# (averaged shifted histogram, Scott 1985): Abstimmung auf ASH_TEILUNG^3 Gittern, je um BUENDEL_M/ASH_TEILUNG versetzt; eine Feinzelle (BUENDEL_M/ASH_TEILUNG)
# gehoert zur Region, wenn ihr Voxel in mehr als ASH_MEHRHEIT der Gitter dasselbe Urteil hat; Laenge = Mittel der Gitter. Test tools/test_gitter_ursprung.py.
ASH_TEILUNG = int(os.environ.get("RCPARK_ASH_TEILUNG", "3"))   # B 3 -> 27 Gitter; gemessen 10.12. (3 Laeufe, schiefe Urspruenge): rote Kante Spanne alt 137-189 m, T2 85-104, T3 27-44, T4 31-45 m; Abstimmung 1,7 s je Referenz
ASH_MEHRHEIT = 0.5          # B Feinzelle in > Haelfte der Gitter schlechter (bzw. besser)
ASH = os.environ.get("RCPARK_ASH", "1") != "0"   # Schalter nur fuer den Vergleich mit dem alten Messgeraet (Gitter 0)


def mesh_laden(stl, obj):
    m = FK.stl_laden(stl, obj.get("stl_massstab", 87) / 1000.0); off = np.zeros(3)
    if obj.get("zentrierung", "huelle") == "huelle":                                    # wie abweichungsfinder.main: jeder Stand in seinem eigenen Rahmen
        c = m.bounds.mean(0); off = np.array([c[0], c[1], m.bounds[0, 2]]); m.apply_translation(-off)
    return m, off


def modell_karten(cam, ray, mesh, P0):
    hit, dep, nrm, cosv, R, t, _ = AF.rendern(cam, ray, mesh, P0)
    ms, mi, mw = AF.modellkanten(hit, dep, nrm)
    return dict(hit=hit, dep=dep, me=ms | mi, mew=ms | mi | mw, R=R, t=t)


# 10.12.2026 (TOR132 Fortsetzung, Kontrolle Tordurchfahrt kurz_20261210_004631: Foto zeigt die offene Durchfahrt mit Strassenbahn, das volle Lineal stimmte 8:3
# fuer ZU - im dunklen Torweg fehlen Fotokanten, jede Laibungskante des offenen Modells zaehlt als 'zuviel_kante'): Finder-Arten, die eine im FOTO VORHANDENE
# Struktur melden, die das Modell nicht erklaert. Fehlende Fotokanten (zuviel_*) sind im Schatten kein Gegenbeleg. Nutzer: tools/erfindung_tor.py (Beleg-Frage).
POSITIV_ARTEN = ("fehlt_kante", "fehlt_bogen", "fehlt_umriss")


def _finder_masken(cam, ray, mesh, hdirs, seg_dir, segnamen, breite, kam_px_fest=AF.KAM_EIGEN):
    """FINDER-LINEAL (07.12., 2. Fassung): AF.foto_messen auf EIN Modell -> (Bild, Arbeitsrahmen, Treffer, Tiefe, Widerspruchsmaske aller Finder-Arten,
    R, t) oder (None, Grund). Grund: die 1. Fassung zaehlte rohe Canny-Kanten und jede Modellkante -> Textur, dunkle Durchfahrt, Palme/Strassenbahn
    = 71 Fehlalarm-Regionen. Der Finder zaehlt nur lange richtungsgleiche Strukturlinien, Stoerer/Fremdverdecker/Himmel raus, Kamera-Tor."""
    r, grund = AF.foto_messen(cam, mesh, ray, hdirs, seg_dir, segnamen, breite, kam_px_fest=kam_px_fest,
                              modellbild_an=getattr(AF, "FOTO_CACHE", False) is False)   # B6 10.12.: Modellbild (Sichtbild, ~0,13 s je Messung) liest hier niemand
    if r is None: return None, grund
    _, info = r; H, W = info["H"], info["W"]
    bad = np.zeros((H, W), bool)
    pos = np.zeros((H, W), bool)                                          # 10.12.2026: nur POSITIVE Fotobelege (Fotostruktur, die das Modell nicht erklaert)
    for k, m in info["erg"].items():
        mk = np.unpackbits(m)[:H * W].reshape(H, W).astype(bool); bad |= mk
        if k in POSITIV_ARTEN: pos |= mk
    dep = info["tiefe"].astype(np.float32); hit = np.isfinite(dep)
    return dict(hit=hit, dep=np.where(hit, dep, np.nan), bad=bad, bad_positiv=pos, R=info["R"], t=info["t"], im=info["im"],
                me=np.unpackbits(info["me"])[:H * W].reshape(H, W).astype(bool), kam_px=info.get("kam_px"), kam_px_eigen=info.get("kam_px_eigen"),
                P0=dict(W=W, H=H, f=info["f"], cx=info["cx"], cy=info["cy"])), None


def lineal_der_referenz(ref):
    """GEPAARTES LINEAL (10.12.2026, Planschritt S2): Kamerarauschen, mit dem der Vergleichsstand gemessen werden muss = das der REFERENZ (alt/Bestenliste)
    in diesem Foto. Grund: tol_px = max(TOL_M/mpp, KAM_FAKTOR x kam_px), kam_px = Median ueber den GANZEN Modellumriss am Himmel - eine Umrissaenderung
    irgendwo (Haube) verschob es 3,0 -> 2,8 px und machte die unveraenderte Westecke 43 -> 129 m 'schlechter'. Die Referenz ist fest und unabhaengig vom
    geprueften Stand (ein kaputter neuer Umriss kann seine eigene Toleranz nicht weiten). -> float oder None (Referenz ohne Himmelsumriss: Rueckfall)."""
    if "kam_px" not in ref: return AF.KAM_EIGEN                                          # Referenz ohne Lineal (Attrappe): eigenes Rauschen, lineal_paar meldet {}
    return ref.get("kam_px")


def foto_vergleich(cam, A, N, hdirs, seg_dir, segnamen, breite, rv):
    """-> (dict je Foto, Masken fuer Bilder) oder (None, Grund). Beide Modelle mit demselben Finder-Lineal und derselben Kamera."""
    a, g = _finder_masken(cam, A[0], A[1], hdirs, seg_dir, segnamen, breite)
    if a is None: return None, f"alt: {g}"
    n, g = _finder_masken(cam, N[0], N[1], hdirs, seg_dir, segnamen, breite, kam_px_fest=lineal_der_referenz(a))   # S2: Lineal der Referenz
    if n is None: return None, f"neu: {g}"
    return masken_vergleich(cam["nr"], a, n, rv)


def lineal_paar(a, n):
    """Sichtbarer Fehlerpfad (S2): {} wenn eine Seite das Lineal nicht traegt (alte Cache-Eintraege/Attrappen), sonst kam_px beider Seiten und
    'lineal_ungepaart' = True, wenn sie verschieden sind (dann ist das Foto KEIN gepaarter Vergleich - zaehlt im Ergebnis, nie still)."""
    if "kam_px" not in a or "kam_px" not in n: return {}
    ka, kn = a.get("kam_px"), n.get("kam_px")
    gleich = (ka is None and kn is None) or (ka is not None and kn is not None and abs(float(ka) - float(kn)) <= 1e-6)
    return dict(kam_px=[ka, kn], lineal_ungepaart=not gleich)


def masken_vergleich(nr, a, n, rv, mit_bild=True):
    """Kern von foto_vergleich auf FERTIGEN Finder-Masken (a = alt, n = neu; je dict hit/dep/bad/me/R/t/P0[/im]) - so kann tools/bestenliste_tor.py die
    Masken eines Referenzstands zwischenspeichern und das neue Modell gegen mehrere Referenzen stellen, ohne es mehrfach zu rendern.
    -> (dict je Foto, Masken fuer Bilder oder None)."""
    P0 = n["P0"]; W, H, f = P0["W"], P0["H"], P0["f"]
    beide = a["hit"] & n["hit"]
    dz = np.where(beide, np.abs(np.nan_to_num(a["dep"]) - np.nan_to_num(n["dep"])), 0)
    chg0 = (a["hit"] ^ n["hit"]) | (beide & (dz > TOL_M))
    lin = lineal_paar(a, n)
    if chg0.sum() < MIN_AENDER_PX: return dict(nr=nr, aender_px=int(chg0.sum()), voxel={}, voxel_fein={}, **lin), None
    dv = np.where(n["hit"], n["dep"], a["dep"]); hv = n["hit"] | a["hit"]
    _, lb = cv2.distanceTransformWithLabels((~hv).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    hy, hx = np.nonzero(hv); zt = np.zeros(lb.max() + 1, np.float32); zt[lb[hy, hx]] = dv[hy, hx]
    zvoll = np.where(hv, dv, zt[lb]).astype(np.float32); mpp = zvoll / f
    tol_px = np.clip(TOL_M / np.maximum(mpp, 1e-4), 2.0, 0.05 * max(W, H)).astype(np.float32)
    kz = int(2 * np.ceil(float(np.median(tol_px[chg0]))) + 1)
    chg = cv2.dilate(chg0.astype(np.uint8), np.ones((kz, kz), np.uint8)).astype(bool)
    schl, bess = n["bad"] & ~a["bad"] & chg, a["bad"] & ~n["bad"] & chg
    # 3D je Pixel (Rahmen des NEUEN Modells wie der Finder: Kameraverschiebung rv zurueck)
    R, t = n["R"], n["t"]; u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    Xc = np.stack([(u - P0["cx"]) / f * zvoll, (v - P0["cy"]) / f * zvoll, zvoll], -1).astype(np.float32)
    P3 = (Xc - t.astype(np.float32)) @ R.astype(np.float32) - rv.astype(np.float32)
    vox = {}; fein = {}
    for maske, s in ((schl, 0), (bess, 1)):
        ys, xs = np.nonzero(maske)
        if not len(ys): continue
        L = mpp[ys, xs].astype(np.float64)
        for ziel, kante in ((vox, BUENDEL_M), (fein, BUENDEL_M / ASH_TEILUNG)):         # grob (Gitter 0) und FEIN (ASH, Ursprung je Gitter verschoben)
            kk = np.floor(P3[ys, xs] / kante).astype(np.int64)
            u_, inv = np.unique(kk, axis=0, return_inverse=True); sm = np.bincount(inv.ravel(), weights=L, minlength=len(u_))
            for key, l in zip(map(tuple, u_.tolist()), sm):
                e = ziel.setdefault(key, [0.0, 0.0]); e[s] += float(l)
    r = dict(nr=nr, aender_px=int(chg0.sum()), schlechter_m=round(float(mpp[schl].sum()), 3), besser_m=round(float(mpp[bess].sum()), 3), voxel=vox, voxel_fein=fein, **lin)
    if not mit_bild or n.get("im") is None: return r, None
    im = cv2.imdecode(n["im"], cv2.IMREAD_COLOR)
    return r, dict(im=im, schl=schl, bess=bess, fe=a["bad"] | n["bad"], me_a=a["me"], me_n=n["me"], R=R, t=t, P0=P0, rv=rv)


def kameras_vereinigen(listen):
    """Vereinigung mehrerer Kamerawahlen nach Kamera (Schluessel nr = Messprotokoll K-<nr>.json, eindeutig; Fotonamen sind es NICHT - gleicher Dateiname in
    mehreren SfM-Teilmodellen), ohne Doppelte, Reihenfolge nach nr - unabhaengig von der Reihenfolge der Staende."""
    out = {}
    for L in listen:
        for c in L or []: out.setdefault(str(c.get("nr") if c.get("nr") is not None else c.get("foto")), c)
    return sorted(out.values(), key=lambda c: (str(c.get("nr", "")), str(c.get("foto"))))


def kameras_gepaart(objp, obj, root, kameras, meshes):
    """10.12.2026 MESSGERAET GEPAART (Kurzketten 1210e -> 1210f: 718 -> 818 m rote Kante ohne Modellaenderung an den Stellen; die Nahsicht
    eigen__video_frames_VID20261123154247__vf_001 lag mit 0,040-0,042 an ABDECK_ANTEIL und kippte je STL): Kamerawahl an JEDEM verglichenen Modell
    (neu + alt/Referenzen), Kamerasatz = Vereinigung -> alle Staende eines Vergleichs mit denselben Fotos, Referenzen fest -> laufuebergreifend stabil.
    -> (kams, n_alle). Test tools/test_kamerasatz_gepaart.py."""
    L = []; n_alle = 0
    for m in meshes:
        if m is None: continue
        k_, n_, _ = AF.kameras_mit_modell(objp, obj, root, kameras, None, m.bounds.T.copy(), mesh=m); L.append(k_); n_alle = max(n_alle, n_)
    return kameras_vereinigen(L), n_alle


def umgebung(objp, obj, mN, kameras=0, seg_dir=None, himmel_dir=None, root=None, wolke=None, weitere=None):
    """Kameras (am NEUEN Modell gewaehlt, wie der Finder; mit weitere = Liste der Vergleichsmodelle: Vereinigung der Wahl an allen, kameras_gepaart),
    Himmel, Segmentierung, Fremdverdecker (Fotowolke nur Verdeckung) -> dict oder None (keine Kameras).
    Gemeinsam fuer aenderung_foto_tor.main und tools/bestenliste_tor.py (eine Stelle)."""
    od = os.path.dirname(objp); root = root or os.path.dirname(os.path.dirname(od))
    kams, n_alle = kameras_gepaart(objp, obj, root, kameras, [mN] + list(weitere or []))
    if not kams: return None
    daten = os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od), "abweichungen")
    seg_dir = seg_dir or os.path.join(daten, "seg"); segnamen = {}
    if os.path.isfile(os.path.join(seg_dir, "namen.json")): segnamen = {int(k): v for k, v in json.load(open(os.path.join(seg_dir, "namen.json"))).items()}
    else: seg_dir = None
    hdirs = FK.himmel_dirs(od, himmel_dir or os.path.join(daten, "himmel"))
    wp = wolke
    if wp is None:                                                                           # wie abweichungsfinder.main: Quelle im Modellrahmen aus wolken.json
        try: wp = next((os.path.join(root, q["pfad"]) if not os.path.isabs(q["pfad"]) else q["pfad"]) for q in json.load(open(os.path.join(od, "wolken.json")))["quellen"]
                       if q.get("rahmen") == "modell" and q["pfad"].endswith(".npy"))
        except Exception: wp = None
    if wp and wp != "aus" and os.path.exists(wp):
        import torch, wolke_verdeckung as WV
        P_ = np.load(wp, mmap_mode="r"); P_ = np.asarray(P_[:: max(1, len(P_) // 8_000_000)], np.float32)
        AF.VERD = WV.Verdecker(P_, dev="cuda" if torch.cuda.is_available() and not os.environ.get("RENDER_CPU") else "cpu"); del P_
        print(f"  Fremdverdecker aus Fotowolke {wp}", flush=True)
    else: wp = None; print("  WARNUNG: ohne Fremdverdecker (keine Fotowolke) - Fotos mit Haus vor dem Turm stimmen mit ab", flush=True)
    rv = np.asarray(kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float)
    nb_txt = nachbar_verdecker_setzen(obj, rv)
    return dict(kams=kams, n_alle=n_alle, hdirs=hdirs, seg_dir=seg_dir, segnamen=segnamen, rv=rv, wolke=wp, nachbar=nb_txt)


NACHBAR_AN = os.environ.get("RCPARK_UMGEBUNG_NACHBAR", "1") != "0"   # Schalter nur fuer die gepaarte Messung alt/neu (0 = alter Weg ohne LoD2-Nachbarn)


def nachbar_verdecker_setzen(obj, rv, quelle=None):
    """NACHBAR-VERDECKER WIE DER FINDER (17.12.2026, P1-L Haube Treppentuermchen, MM92): abweichungsfinder.main setzt seit 09.12. AF.NACHBAR (LoD2-
    Nachbarhaeuser vor dem Modell = Pixel zaehlen nicht, nachbar_maske in AF.foto_messen) - dieses geteilte Lineal (aenderung_foto_tor, bestenliste_tor,
    erfindung_tor) setzte es NIE (Geschwister von ZEITV, test_bestenliste_zeitv). Kurzkette kurz_20261217_112855: bestenliste@x1.8y23.2z13.5 ROT
    15,1 m, 13 Fotos schlechter / 8 besser - 10 der 12 'schlechter'-Fotos zeigen die Haube gar nicht (Haeuser der Strassenzeile davor, z. B.
    commons_orig2__015, das der Finder-Kommentar vom 09.12. schon als '98 % hinter Haeusern' nennt); die Haube hatte sich nur um <= 3 cm geaendert.
    Nachbarn stehen fest in der Welt: Kamerarahmen (rv) ja. -> Beschreibung (nie still). Test tools/test_umgebung_verdecker.py."""
    AF.NACHBAR = None; AF.NACHBAR_PX.clear(); AF.NACHBAR_HIMMEL_PX.clear(); AF.NACHBAR_UNTER_DACH.clear()
    if not NACHBAR_AN:
        txt = "aus (RCPARK_UMGEBUNG_NACHBAR=0, alter Weg)"
    else:
        try: nb_, txt = AF.nachbarn_laden(obj, quelle)
        except Exception as e: nb_, txt = None, f"FEHLER beim Laden ({type(e).__name__}: {e})"
        if nb_ is not None:
            try: from trimesh.ray.ray_pyembree import RayMeshIntersector              # wie abweichungsfinder.main
            except Exception: from trimesh.ray.ray_triangle import RayMeshIntersector
            nb_.apply_translation(np.asarray(rv, float)); AF.NACHBAR = dict(mesh=nb_, ray=RayMeshIntersector(nb_), quelle=txt)
    print(f"  Nachbar-Verdecker: {txt}" + ("" if AF.NACHBAR is not None else " - WARNUNG: Fotos mit Nachbarhaus vor dem Modell stimmen mit ab"), flush=True)
    return txt


def _netto(vx, r):
    """Je Voxel die Netto-Laenge (schlechter - besser) ueber die (2r+1)^3-Nachbarschaft EINES Fotos. Grund (07.12., 1206d->1207c 71 Regionen):
    ein Detail-Umbau verschiebt Kanten um eine Voxelkante (Uhrziffern: hier zu viel, daneben besser) - oertlich verrechnet ist das 0. Ueber die
    GANZE Region verrechnet (erster Versuch) ging das Vordach verloren (61 Fotos netto besser durch Verbesserungen daneben) -> nur oertlich."""
    if r <= 0: return {k: w - b for k, (w, b) in vx.items()}
    out = {}
    for k in vx:
        out[k] = sum(vx[q][0] - vx[q][1] for q in ((k[0] + dx, k[1] + dy, k[2] + dz) for dx in range(-r, r + 1) for dy in range(-r, r + 1)
                                                   for dz in range(-r, r + 1)) if q in vx)
    return out


def _abstimmung(fotos, r, schluessel="voxel"):
    """Je Voxel: Fotos schlechter/besser + Summe der Netto-Laengen; Urteil je Voxel (MIN_FOTOS, QUOTE). -> (st, {urteil: set(voxel)})."""
    st = {}
    for F in fotos:
        for key, d in _netto(F[schluessel], r).items():
            if abs(d) <= STIMME_M: continue
            e = st.setdefault(key, dict(s=set(), b=set(), d=0.0)); (e["s"] if d > 0 else e["b"]).add(F["nr"]); e["d"] += d
    V = {"schlechter": {k for k, e in st.items() if len(e["s"]) >= MIN_FOTOS and len(e["s"]) / (len(e["s"]) + len(e["b"])) >= QUOTE},
         "besser": {k for k, e in st.items() if len(e["b"]) >= MIN_FOTOS and len(e["b"]) / (len(e["s"]) + len(e["b"])) >= QUOTE}}
    return st, V


def _komponenten(V):
    out = []; gesehen = set()
    for k0 in sorted(V):
        if k0 in gesehen: continue
        comp = []; stack = [k0]; gesehen.add(k0)
        while stack:
            k = stack.pop(); comp.append(k)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        q = (k[0] + dx, k[1] + dy, k[2] + dz)
                        if q in V and q not in gesehen: gesehen.add(q); stack.append(q)
        out.append(comp)
    return out


def _gitter_fotos(fotos, o, T):
    """Feinzellen eines Fotos -> Voxel des um o (Feinzellen, 0..T-1 je Achse) verschobenen Gitters: Voxel j umfasst Feinzellen T*j - o .. T*j - o + T-1."""
    out = []
    for F in fotos:
        g = {}
        for (i, j, k), (w, b) in (F.get("voxel_fein") or {}).items():
            key = ((i + o[0]) // T, (j + o[1]) // T, (k + o[2]) // T); e = g.setdefault(key, [0.0, 0.0]); e[0] += w; e[1] += b
        out.append(dict(nr=F["nr"], voxel=g))
    return out


def regionen_ash(fotos, r, T=None, mehrheit=None):
    """GEMITTELTE VERSCHOBENE GITTER (10.12.2026 M1): Abstimmung wie regionen() auf T^3 Gittern (Ursprung je um BUENDEL_M/T versetzt), Feinzelle im Urteil,
    wenn ihr Voxel in > mehrheit der Gitter so urteilt; Regionen = 26er-Komponenten der Feinzellen; Laenge = Mittel ueber die Gitter (Summe der Netto-Laengen
    der Voxel, die Feinzellen der Region tragen); Fotos = Vereinigung. Gleiche Feldnamen wie regionen()."""
    T = T or ASH_TEILUNG; mehrheit = ASH_MEHRHEIT if mehrheit is None else mehrheit
    offs = [(a, b, c) for a in range(T) for b in range(T) for c in range(T)]; G = []
    for o in offs:
        st, V = _abstimmung(_gitter_fotos(fotos, o, T), r); G.append((o, st, V))
    zellen = set().union(*[set(F.get("voxel_fein") or {}) for F in fotos]) if fotos else set()
    rand = set()                                                                              # Feinzellen in Urteils-Voxeln, die keine Messzelle tragen
    for o, st, V in G:
        for kk in V["schlechter"] | V["besser"]:
            for dx in range(T):
                for dy in range(T):
                    for dz in range(T): rand.add((kk[0] * T - o[0] + dx, kk[1] * T - o[1] + dy, kk[2] * T - o[2] + dz))
    zellen |= rand
    out = []; Bf = BUENDEL_M / T
    for urteil in ("schlechter", "besser"):
        Z = set()
        for f in zellen:
            n = sum(1 for o, st, V in G if ((f[0] + o[0]) // T, (f[1] + o[1]) // T, (f[2] + o[2]) // T) in V[urteil])
            if n > mehrheit * len(G): Z.add(f)
        for comp in _komponenten(Z):
            L_ = []; fs, fb = set(), set()
            for o, st, V in G:
                ks = {((f[0] + o[0]) // T, (f[1] + o[1]) // T, (f[2] + o[2]) // T) for f in comp} & V[urteil]
                L_.append(abs(sum(st[k]["d"] for k in ks)))
                for k in ks: fs |= st[k]["s"]; fb |= st[k]["b"]
            K = np.array(comp, float) * Bf
            out.append(dict(urteil=urteil, voxel=round(len(comp) / T ** 3, 2), mitte=[round(float(x), 2) for x in (K.mean(0) + Bf / 2)],
                            kasten=[[round(float(x), 2) for x in K.min(0)], [round(float(x), 2) for x in K.max(0) + Bf]],
                            fotos_schlechter=sorted(fs), fotos_besser=sorted(fb), n_schlechter=len(fs), n_besser=len(fb),
                            laenge_m=round(float(np.mean(L_)), 2), gitter=len(G)))
    out.sort(key=lambda r: (r["urteil"] != "schlechter", -r["laenge_m"]))
    return out


def regionen(fotos, netto_r=None, ash=None):
    """Voxel-Abstimmung (oertlich verrechnet, NETTO_R) ueber die Fotos -> zusammenhaengende Regionen (26er-Nachbarschaft) je Urteil.
    ash (Standard ASH): gemittelte verschobene Gitter (regionen_ash), wenn alle Fotos 'voxel_fein' tragen; sonst ein Gitter (Ursprung 0) wie bis 10.12."""
    r = NETTO_R if netto_r is None else netto_r
    if (ASH if ash is None else ash) and any("voxel_fein" in F for F in fotos) and all("voxel_fein" in F or not F.get("voxel") for F in fotos):   # Foto ohne Aenderung zaehlt nicht
        return regionen_ash(fotos, r)
    st = {}
    for F in fotos:
        for key, d in _netto(F["voxel"], r).items():
            if abs(d) <= STIMME_M: continue
            e = st.setdefault(key, dict(s=set(), b=set(), d=0.0)); (e["s"] if d > 0 else e["b"]).add(F["nr"]); e["d"] += d
    out = []
    for urteil, sel in (("schlechter", lambda e: len(e["s"]) >= MIN_FOTOS and len(e["s"]) / (len(e["s"]) + len(e["b"])) >= QUOTE),
                        ("besser", lambda e: len(e["b"]) >= MIN_FOTOS and len(e["b"]) / (len(e["s"]) + len(e["b"])) >= QUOTE)):
        V = {k for k, e in st.items() if sel(e)}; gesehen = set()
        for k0 in V:
            if k0 in gesehen: continue
            comp = []; stack = [k0]; gesehen.add(k0)
            while stack:
                k = stack.pop(); comp.append(k)
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        for dz in (-1, 0, 1):
                            q = (k[0] + dx, k[1] + dy, k[2] + dz)
                            if q in V and q not in gesehen: gesehen.add(q); stack.append(q)
            K = np.array(comp, float) * BUENDEL_M; fs = set().union(*[st[k]["s"] for k in comp]); fb = set().union(*[st[k]["b"] for k in comp])
            out.append(dict(urteil=urteil, voxel=len(comp), mitte=[round(float(x), 2) for x in (K.mean(0) + BUENDEL_M / 2)],
                            kasten=[[round(float(x), 2) for x in K.min(0)], [round(float(x), 2) for x in K.max(0) + BUENDEL_M]],
                            fotos_schlechter=sorted(fs), fotos_besser=sorted(fb), n_schlechter=len(fs), n_besser=len(fb),
                            laenge_m=round(abs(sum(st[k]["d"] for k in comp)), 2)))
    out.sort(key=lambda r: (r["urteil"] != "schlechter", -r["laenge_m"]))
    return out


def _ausschnitt(reg, m, rand=1.0):
    """Kasten der Region (Modellrahmen) ins Foto projizieren -> Pixelrechteck (x0, y0, x1, y1) oder None."""
    k0, k1 = np.array(reg["kasten"][0]) - rand, np.array(reg["kasten"][1]) + rand
    E = np.array([[x, y, z] for x in (k0[0], k1[0]) for y in (k0[1], k1[1]) for z in (k0[2], k1[2])]) + m["rv"]
    Xc = E @ m["R"].T + m["t"]
    if (Xc[:, 2] <= 0.5).any(): return None
    P0 = m["P0"]; u = P0["f"] * Xc[:, 0] / Xc[:, 2] + P0["cx"]; v = P0["f"] * Xc[:, 1] / Xc[:, 2] + P0["cy"]
    x0, x1 = int(max(0, u.min())), int(min(P0["W"], u.max())); y0, y1 = int(max(0, v.min())), int(min(P0["H"], v.max()))
    return (x0, y0, x1, y1) if x1 - x0 > 20 and y1 - y0 > 20 else None


def bild(reg, masken, pfad, n=3):
    """Je Foto der AUSSCHNITT der Region dreimal: Foto mit Fotokanten (weiss) | ALT: Modellkanten alt (blau), gruen = nur alt widerspricht |
    NEU: Modellkanten neu (gelb), rot = nur neu widerspricht."""
    nrs = [x for x in (reg["fotos_schlechter"] if reg["urteil"] == "schlechter" else reg["fotos_besser"]) if x in masken]
    kacheln = []
    for nr in nrs:
        m = masken[nr]; ab = _ausschnitt(reg, m)
        if ab is None: continue
        x0, y0, x1, y1 = ab; im = m["im"][y0:y1, x0:x1]
        f_ = im.copy(); f_[m["fe"][y0:y1, x0:x1]] = (255, 255, 255)
        al = im.copy(); al[m["me_a"][y0:y1, x0:x1]] = (255, 120, 0); al[cv2.dilate(m["bess"][y0:y1, x0:x1].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = (0, 200, 0)
        ne = im.copy(); ne[m["me_n"][y0:y1, x0:x1]] = (0, 220, 255); ne[cv2.dilate(m["schl"][y0:y1, x0:x1].astype(np.uint8), np.ones((3, 3), np.uint8)) > 0] = (0, 0, 255)
        zeile = np.hstack([f_, al, ne]); s = 260.0 / zeile.shape[0]; zeile = cv2.resize(zeile, (int(zeile.shape[1] * s), 260))
        cv2.putText(zeile, nr[:36] + "  FOTO | ALT | NEU", (5, 16), 0, 0.45, (255, 255, 255), 1); kacheln.append(zeile)
        if len(kacheln) >= n: break
    if kacheln:
        b = max(k.shape[1] for k in kacheln); kacheln = [np.pad(k, ((0, 0), (0, b - k.shape[1]), (0, 0)), constant_values=255) for k in kacheln]
    if kacheln:
        kopf = np.full((30, b, 3), 255, np.uint8)
        cv2.putText(kopf, f"{reg['urteil'].upper()} z {reg['mitte'][2]} m, {reg['n_schlechter']} Fotos schlechter / {reg['n_besser']} besser, {reg['laenge_m']} m",
                    (5, 21), 0, 0.6, (0, 0, 0), 1)
        cv2.imwrite(pfad, np.vstack([kopf] + kacheln), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("objekt"); ap.add_argument("--alt", required=True); ap.add_argument("--neu", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--kameras", type=int, default=0); ap.add_argument("--breite", type=int, default=AF.BREITE)
    ap.add_argument("--seg_dir"); ap.add_argument("--himmel_dir"); ap.add_argument("--root"); ap.add_argument("--bilder", type=int, default=12)
    ap.add_argument("--wolke", help="Fotowolke (npy, Modellrahmen) nur fuer Fremdverdecker; Standard wie Finder aus wolken.json; 'aus' = keine")
    ap.add_argument("--nur_regionen", action="store_true", help="nur Abstimmung neu aus DIR/voxel_je_foto.pkl (ohne Rendern, ohne Bilder)")
    a = ap.parse_args(argv); t0 = time.time()
    AF.KANTENTIEFE = False   # Tiefen-Sweep nur fuer Finder-Flecken, hier unbenutzt (Laufzeit)
    if a.nur_regionen:
        import pickle; d = pickle.load(open(os.path.join(a.aus, "voxel_je_foto.pkl"), "rb")); R_ = regionen(d["fotos"])
        for i, r in enumerate(R_[:20]):
            print(f"AENDERUNG {r['urteil'].upper()} #{i + 1}: z {r['mitte'][2]} m, Mitte {r['mitte'][:2]}, Kasten {r['kasten']}, "
                  f"{r['n_schlechter']} schlechter / {r['n_besser']} besser, Laenge {r['laenge_m']} m")
        schl = [r for r in R_ if r["urteil"] == "schlechter"]
        print(f"ERGEBNIS aenderung_foto_tor (nur_regionen): {len(schl)} Region(en) SCHLECHTER, {len(R_) - len(schl)} besser")
        return 5 if schl else 0
    for p in (a.alt, a.neu):
        if not os.path.isfile(p): print(f"KEIN URTEIL: {p} fehlt"); return 2
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp))
    mA, offA = mesh_laden(a.alt, obj); mN, offN = mesh_laden(a.neu, obj)
    if np.linalg.norm(offA - offN) > 0.01: print(f"  Hinweis: Huellen-Zentrierung alt/neu verschieden um {np.linalg.norm(offA - offN):.3f} m (je Stand eigener Rahmen wie der Finder)")
    U = umgebung(objp, obj, mN, a.kameras, a.seg_dir, a.himmel_dir, a.root, a.wolke, weitere=[mA])   # 10.12.: alt und neu mit demselben Kamerasatz
    if U is None: print("KEIN URTEIL: keine Kameras"); return 2
    kams, n_alle, hdirs, seg_dir, segnamen, rv = (U[k] for k in ("kams", "n_alle", "hdirs", "seg_dir", "segnamen", "rv"))
    mA.apply_translation(rv); mN.apply_translation(rv); A = (RayMeshIntersector(mA), mA); N = (RayMeshIntersector(mN), mN)
    print(f"aenderung_foto_tor: alt {os.path.basename(a.alt)} ({len(mA.faces)}), neu {os.path.basename(a.neu)} ({len(mN.faces)}), {len(kams)}/{n_alle} Kameras", flush=True)
    fotos = []; masken = {}; gruende = {}
    for cam in kams:
        if np.linalg.norm(np.asarray(cam["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - rv) > 1e-6: gruende[cam["nr"]] = "anderer Rahmen"; continue
        r, g = foto_vergleich(cam, A, N, hdirs, seg_dir, segnamen, a.breite, rv)   # (dict, Masken) | (dict, None) ohne Aenderung | (None, Grund)
        if r is None: gruende[cam["nr"]] = g; continue
        fotos.append(r)
        if isinstance(g, dict): masken[cam["nr"]] = g
    F = fotos
    os.makedirs(a.aus, exist_ok=True)
    import pickle; pickle.dump(dict(fotos=F, gruende=gruende), open(os.path.join(a.aus, "voxel_je_foto.pkl"), "wb"))   # Neuauswertung: --nur_regionen
    R_ = regionen(F)
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
    for i, reg in enumerate(R_[:a.bilder]):
        reg["bild"] = os.path.join(a.aus, "bilder", f"r{i + 1:02d}.jpg"); bild(reg, masken, reg["bild"])
    schl = [r for r in R_ if r["urteil"] == "schlechter"]
    erg = dict(werkzeug="tools/aenderung_foto_tor.py", alt=os.path.abspath(a.alt), neu=os.path.abspath(a.neu), kameras=len(kams), fotos_verglichen=len(F),
               fotos_mit_aenderung=sum(1 for x in F if x["voxel"]), nicht=gruende,
               lineal_ungepaart=sum(1 for x in F if x.get("lineal_ungepaart")),                  # S2: muss 0 sein (gleiches kam_px je Foto)
               konstanten=dict(TOL_M=TOL_M, BUENDEL_M=BUENDEL_M, MIN_FOTOS=MIN_FOTOS, STIMME_M=STIMME_M, QUOTE=round(QUOTE, 3), MIN_AENDER_PX=MIN_AENDER_PX),
               regionen=R_, je_foto=[{k: v for k, v in x.items() if k != "voxel"} for x in F], laufzeit_s=round(time.time() - t0, 1))
    json.dump(erg, open(os.path.join(a.aus, "aenderung_foto_tor.json"), "w"), indent=1)
    if erg["lineal_ungepaart"]: print(f"WARNUNG LINEAL UNGEPAART: {erg['lineal_ungepaart']} Fotos mit verschiedenem kam_px alt/neu - Vergleich dort nicht gepaart", flush=True)
    for i, r in enumerate(R_[:20]):
        print(f"AENDERUNG {r['urteil'].upper()} #{i + 1}: z {r['mitte'][2]} m, Mitte {r['mitte'][:2]}, Kasten {r['kasten']}, {r['n_schlechter']} Fotos schlechter / "
              f"{r['n_besser']} besser, Laenge {r['laenge_m']} m{(' -> ' + r['bild']) if r.get('bild') else ''}", flush=True)
    print(f"ERGEBNIS aenderung_foto_tor: {len(schl)} Region(en) SCHLECHTER, {len(R_) - len(schl)} besser; {erg['fotos_mit_aenderung']}/{len(F)} Fotos sehen eine Aenderung "
          f"({erg['laufzeit_s']:.0f} s) -> {os.path.join(a.aus, 'aenderung_foto_tor.json')}", flush=True)
    return 5 if schl else 0


if __name__ == "__main__":
    sys.exit(main())
