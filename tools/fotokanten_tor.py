#!/usr/bin/env python3
"""fotokanten_tor.py - GENERISCHES FOTO-KANTEN-TOR OHNE HANDZONEN (28.11.2026, Nutzer: "GENERALISIERT fuer ALLE Bauteile. Ueber Fotokanten erkennen
wir die echte Struktur. Das muss der Massstab fuer einen Test sein.").
Verwandt: tools/bestand_tor.py (Zonen aus neben_details), tools/endmodell_tor.py (Zonen aus elemente/koerper_auto), tools/foto_diff.py, tools/foto_tor_bezug.py; tools/bestand_tor.py (Foto-F1 je Bauteilzone gegen Bestand), tools/foto_diff.py (Kontur Modell gegen Foto), tools/foto_tor_bezug.py, tools/stufigkeit_tor.py.

Warum: das Bestand-Tor (tools/bestand_tor.py) prueft nur die ~15 Zonen aus neben_details (Fenster, Tuer, Uhr, Laterne, Spitze, Vorbau). Turmdach, Traufe,
Galerie, Waende, Torweg, Treppenturm-Dach hatten KEINE Zone -> das abgestumpfte Dach mit Krempe und schwebender Laterne (Kette 1127b) konnte nie rot werden.
Hier gibt es keine Zonenliste: JEDE Modellflaeche wird bewertet, Zonen ENTSTEHEN aus schlechter Uebereinstimmung.

Verfahren (CPU, Embree-Strahlen, kein GPU-Bedarf; ~1,9 GB RAM bei 3,5 Mio Dreiecken, ~1 s je Kamera bei 960 px):
  1. ZELLEN statt Handzonen: jeder Modellpixel gehoert ueber seinen 3D-Trefferpunkt zu einer festen Zelle = Seite (Lage zur Bauwerksmitte aus objekt.json
     rahmen_wand; Namen nach seiten_konvention) x Hoehenband (--z_m 2,5 m) x Querlage entlang der Seite (--quer_m 4 m), z. B. 'Ost z42.5-45 x-4..0'.
     Die Flaechenklasse (Wand/Dach/Flach aus der Dreiecksnormale) gibt nur den Zonennamen. Feste Zellen, damit zwei Staende mit anderer Dachform
     dieselben Zellen haben (gepaarter Vergleich); je Pixel, weil grosse Dreiecke mehrere Zellen ueberspannen.
  2. Je registrierter Kamera (messprotokoll/K-*.json, sfm_guete 'gut', ueber 12 Blickrichtungs-Sektoren verteilt) Strahl-Render: Dreieck/Tiefe/Normale/Zelle
     je Pixel. Modellkanten = Umriss gegen leer, Tiefensprung (vorderes Teil), Knick > 30 Grad. Sichtbarkeit: nur zuerst getroffene, nicht streifende
     (|cos| >= 0,15) Flaechen; Zelle zaehlt in einer Kamera erst ab --min_px Pixeln, Urteil erst ab --min_kam Kameras (sonst SCHWACH = nicht bewertet).
     FOTOKANTEN NUR AUS DEM FOTO (keine Zirkularitaet): Canny (Otsu) auf dem entzerrten Foto; Fotoumriss = Rand der Himmelsmaske (foto_pick.himmel,
     Cache audit/himmel_cache; fehlende werden in --himmel_dir nachgerechnet, Filmrand der Dias abgeschnitten). Duenne Nicht-Himmel-Reste (Leitungen) weg.
  3. Masse je Kantenpixel in PIXELN (Urteil; Kamerafehler ist in px etwa konstant) und cm (Bericht = px x Tiefe / f), gekappt bei --kappe_m:
       kanten_cm  innere Modellkante -> naechste Fotokante (erfundene Form)
       umriss_cm  Modellumriss, an dem das Foto aussen Himmel zeigt -> Fotoumriss (Ueberstand/Krempe/zu breites Dach)
       fehlt_cm   Fotoumriss UEBER dem naechsten Modellumriss (ueberwiegend senkrecht) -> fehlende Hoehe (stumpfer Helm); seitliche Baeume zaehlen nicht
       luecke_cm  Modell leer, Foto Bauwerk, senkrecht darueber und darunter Modell -> Spalthoehe (schwebende Laterne)
  4. SCHWELLE je Mass (keine Handschwelle): Median + 3 x 1,4826 x MAD der Wandzellen des BEZUGSSTANDS (bei < 10 Wandzellen alle Zellen), mind. 1 px
     (Rasteraufloesung); einmal mit --schwelle_setzen hergeleitet und mit Herkunft (STL, Lauf, Commit) in der Bestwert-Datei abgelegt.
  5. RATSCHE (--best): je Zelle und Mass Bestwert + Kamerawerte + Herkunft. RUECKSCHRITT, wenn gepaart ueber dieselben Kameras mean(neu - best) in px
     > 2 x Standardfehler UND > Mindest-Effekt (1,4826 x MAD der guten Wandzellen des Bezugsstands, mind. 0,25 px). --fortschreiben nur ohne Rueckschritt.
  6. ROT (absolut, 'Modell passt nicht zu den Fotokanten'): Zellwert > Schwelle UND Mehrheit der Kameras > Schwelle UND (keine Bezugszelle ODER gepaart
     schlechter als der Bezug) - wo der Bezug an denselben Fotos genauso abweicht, ist es ein Messartefakt (Baum, Himmelsmaske, Kamera): Vermerk 'wie_bezug'.
     ZONEN = raeumlich beruehrende rote Zellen (Kasten +-0,6 m), Name = haeufigste Flaechenklassen + Hoehe, Reihenfolge nach Schwere (Summe Wert/Schwelle).
Ausgabe: JSON (--aus): zellen ('gruppen'), zonen, rueckschritt, schwelle mit Herleitung; Bilder (--bilder): je Zone 3 Kameras, Uebersicht, --bild_kams
  Ausschnitte. Farben: Modellkanten gruen (<= Schwelle) .. rot (>= 2 x Schwelle), Fotoumriss hellblau, fehlende Form magenta, Luecke orange, Zone gelb.
rc: 0 = gruen, 4 = ROT, 6 = RUECKSCHRITT gegen Bestwert (wie bestand_tor/gesamtkette), 2 = kein Urteil, 1 = Absturz.
HINWEIS-TOR (28.11.): in der Kette zunaechst nur Hinweis, kein Abbruch.
Bezugsstand Schwabentor (Beweis 28.11.): Handmodell schwab_v3 (Massstab laut PLAN_HANDMODELL_IN_KETTE) - ANNAHME: seine Wandzellen sind 'gut'.

Aufruf (venv-seg wegen embreex):
  /media/oem/scan/venv-seg/bin/python -I tools/fotokanten_tor.py modelle/<obj>/objekt.json --stl S.stl --aus A.json [--bilder D] [--best B.json]
     [--kameras 60] [--min_px 12] [--kam_teil a|b] [--verschieben 0.25,0,0] [--schwelle_setzen] [--fortschreiben] [--himmel_dir D] [--bild_kams K..] [--lauf NAME]
Vorlaeufer (wiederverwendet/abgegrenzt): foto_diff.py/teil_fotoform.py (Foto-F1 je Generator-Teil, GPU, Teile muessen exportiert sein), foto_kanten_loop.py
(Martinstor, feste Hoehenregionen von Hand), rippen_f1.py (Kasten von Hand), bestand_tor.py (Handzonen aus neben_details). Fotokanten-Logik wie foto_diff
(entzerren mit k1, Canny), Kameralader fehlteile_finden.k_datei/kamera_laden-Format, Himmelsmaske foto_pick.himmel (Cache).
"""
import sys, os, json, glob, math, time, argparse, hashlib, subprocess
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
RC_GRUEN, RC_KEIN, RC_ROT, RC_RUECK = 0, 2, 4, 6
MASSE = ("umriss_cm", "kanten_cm", "fehlt_cm", "luecke_cm")


# ---------------------------------------------------------------- Gruppen aus der Geometrie
def seite_von(nx, ny, konv):
    """Himmelsrichtung einer waagerechten Richtung nach objekt.json seiten_konvention (+x/-x/+y/-y -> Name)."""
    if abs(nx) >= abs(ny): return konv.get("+x" if nx >= 0 else "-x", "+x" if nx >= 0 else "-x")
    return konv.get("+y" if ny >= 0 else "-y", "+y" if ny >= 0 else "-y")


def flaechenklasse(m):
    """Je Dreieck die Flaechenklasse aus der Normalen: 0-3 Wand (+x,-x,+y,-y), 4-7 Dach (schraeg, gleiche Seiten), 8 Flach. Die waagerechte Normale wird
    vom Bauwerksmittelpunkt weg gedreht (Netznormalen sind uneinheitlich orientiert)."""
    N = np.asarray(m.face_normals, np.float64); C = np.asarray(m.triangles_center, np.float64)
    mitte = 0.5 * (m.bounds[0] + m.bounds[1])
    nz = N[:, 2]; nxy = N[:, :2]; sg = np.sign((nxy * (C[:, :2] - mitte[:2])).sum(1)); sg[sg == 0] = 1; nxy = nxy * sg[:, None]
    flach = np.abs(nz) > 0.9; schraeg = (np.abs(nz) > 0.3) & ~flach
    ax = np.abs(nxy[:, 0]) >= np.abs(nxy[:, 1])
    sk = np.where(ax, np.where(nxy[:, 0] >= 0, 0, 1), np.where(nxy[:, 1] >= 0, 2, 3))
    return np.where(flach, 8, np.where(schraeg, 4 + sk, sk)).astype(np.int8)


def gruppen_schluessel(P, mitte, z_m, quer_m):
    """Gruppe je PIXEL = feste 3D-ZELLE aus dem Trefferpunkt (Modellrahmen): Seite (Lage zur festen Bauwerksmitte, objekt.json rahmen_wand) x Hoehenband
    x Querlage entlang dieser Seite. Feste Zellen statt Flaechenklassen, damit zwei Staende mit anderer Dachform dieselben Zellen haben (gepaarter
    Vergleich je Zelle); die Flaechenklasse (Wand/Dach/Flach) gibt nur den Namen. Je Pixel statt je Dreieck: grosse Dreiecke ueberspannen mehrere Zellen."""
    dx = P[:, 0] - mitte[0]; dy = P[:, 1] - mitte[1]; ax = np.abs(dx) >= np.abs(dy)
    sk = np.where(ax, np.where(dx >= 0, 0, 1), np.where(dy >= 0, 2, 3)).astype(np.int64)
    zb = np.floor(P[:, 2] / z_m).astype(np.int64)
    qb = np.floor(np.where(ax, P[:, 1], P[:, 0]) / quer_m).astype(np.int64)
    return (sk * 1000 + np.clip(zb + 100, 0, 999)) * 1000 + np.clip(qb + 500, 0, 999)


def gruppe_info(s, konv, z_m, quer_m, kl_anteile=None):
    s = int(s); qb_ = s % 1000 - 500; s //= 1000; zb_ = s % 1000 - 100; k = s // 1000
    sn = [konv.get(x, x) for x in ("+x", "-x", "+y", "-y")]; ach = "y" if k < 2 else "x"
    klasse = "Wand"
    if kl_anteile is not None and kl_anteile.sum() > 0:
        km = int(np.argmax(kl_anteile)); klasse = "Wand" if km < 4 else "Dach" if km < 8 else "Flach"
    return dict(name=f"{sn[k]} z{zb_ * z_m:g}-{(zb_ + 1) * z_m:g} {ach}{qb_ * quer_m:g}..{(qb_ + 1) * quer_m:g}", klasse=klasse, seite=sn[k])


# ---------------------------------------------------------------- Kameras
ZUSATZ_MARKE = "zusatz:"      # kameras_zusatz.MARKE: kamera.quelle = 'zusatz:<ordner> (...)', Netz <ordner>/sparse_handy/0
_ZUSATZ_GUETE = {}            # Netzpfad -> {foto ohne Endung: kamera_sfm_guete-Eintrag} (je Prozess einmal, ~2 s je Netz)


def klasse_nachtrag(nr, k):
    """KET195 (16.12.2026): SfM-Klasse einer Zusatzkamera, deren K-Datei vor dem 08.12. geschrieben wurde (kameras_zusatz speicherte nur n_beob; Fix
    f5990ae83 ohne Daten-Nachzug -> 512 Kameras ohne Klasse, alle Handyfotos 26./28./29.11.). Gleiche Rechnung wie kameras_zusatz heute
    (kamera_sfm_guete.guete auf <ordner>/sparse_handy/0, gleiche Schwellen). Nur wenn n_beob des Netzes == n_beob der K-Datei (dasselbe Netz, aus dem
    die Pose stammt). -> Klasse oder None (dann bleibt die Kamera unbewertet). RCPARK_KLASSE_NACHTRAG=0 schaltet ab (Nullkontrolle/altes Messgeraet)."""
    if os.environ.get("RCPARK_KLASSE_NACHTRAG", "1") == "0": return None
    q = str(k.get("quelle") or "")
    if not q.startswith(ZUSATZ_MARKE): return None
    sp = os.path.join(q[len(ZUSATZ_MARKE):].split(" (")[0].strip(), "sparse_handy", "0")
    if sp not in _ZUSATZ_GUETE:
        G = {}
        if os.path.isfile(os.path.join(sp, "images.bin")):
            try:
                import kamera_sfm_guete as KG
                G = {os.path.splitext(n_)[0]: v for n_, v in KG.guete(sp).items()}
            except Exception as ex: print(f"WARNUNG klasse_nachtrag: Netz {sp} nicht lesbar ({ex!r})", file=sys.stderr, flush=True)
        _ZUSATZ_GUETE[sp] = G
    g = _ZUSATZ_GUETE[sp].get(nr) or {}
    if not g.get("klasse") or int(g.get("n_beob") or -1) != int((k.get("sfm_guete") or {}).get("n_beob") or -2): return None
    return g["klasse"]


def kameras_waehlen(objp, obj, root, n, teil=None, gute=("gut",)):
    """Registrierte Kameras mit Foto, gleichmaessig ueber die Blickrichtung (Azimut um den Rahmen) verteilt. teil 'a'/'b' = jede zweite je Sektor (Tauschtest)."""
    od = os.path.dirname(os.path.abspath(objp)); L = []
    import pfade
    alle, unbewertet, andere_klasse, ohne_foto, ungeprueft = [], [], [], [], []              # 08.12.2026 STILLER EINGABEVERLUST: jeder Ausschluss wird gezaehlt
    # M1 10.12.2026: POSENBELEG AUS DEN FOTOKANTEN (tools/kamera_kanten_guete.py -> audit/kamera_kanten_guete.json): Kamera ohne SfM-Klasse oder 'grob'
    # mit 'kanten_gut' (Modell-Rueckprojektion mind. so gut wie Q_REF der SfM-'gut'-Kameras, gleiche Pose-Kennung) ist belegt -> zugelassen, gezaehlt.
    import kamera_kanten_guete as KKG
    kg = KKG.laden(od) if "gut" in gute else {}; gehoben = []; nachgetragen = []
    for kp in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        try: K = json.load(open(kp))
        except Exception: continue
        k = K.get("kamera")
        if not k or "rvec" not in k: continue
        nr = os.path.basename(kp)[2:-5]; alle.append(nr); kl = __import__("kamera_sfm_guete").klasse(k)
        # REGEL (08.12.2026): ohne sfm_guete.klasse = Pose unbewertet (alte kameras_zusatz-Eintraege) -> nicht im Finder, aber gezaehlt.
        # 17.12.2026: kamera_verfeinern-Kameras heissen 'ungeprueft' (Wandpunkte aus dem Modell = Eigenbezug) - wie unbewertet behandelt, getrennt gezaehlt
        if not kl:                                                           # KET195 16.12.: alte kameras_zusatz-Eintraege -> Klasse aus ihrem SfM-Netz nachtragen
            kl = klasse_nachtrag(nr, k)                                      # ANNAHME (Zusammenfuehrung 18.12.): Nachtrag liefert die gespeicherte Pixel-Klasse, nicht das Winkelmass
            if kl: nachgetragen.append(nr)
        kb = kg.get(nr)
        if kl in KKG.ZULASSBAR and kb and kb[0] == "kanten_gut" and kb[1] == KKG.pose_kennung(k): gehoben.append(nr); kl = "gut"
        if kl == "ungeprueft" and "ungeprueft" not in gute: unbewertet.append(nr); ungeprueft.append(nr); continue
        if not kl: unbewertet.append(nr); continue
        if kl not in gute: andere_klasse.append(nr); continue
        fd = os.path.join(root, obj["fotos_dir"]); fp = __import__("pfade").foto_zu_nr(fd, nr)   # 17.12.2026 kamera1: exakt statt nr_* zuerst
        fp = fp or pfade.foto_aus_k(k)                                       # 08.12.2026: Zusatzkameras (Handy) liegen unter kamera.bild_datei
        if not fp: ohne_foto.append(nr); continue
        R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); C = -R.T @ np.array(k["t"], float)
        az = math.degrees(math.atan2(C[1], C[0])) % 360
        L.append(dict(nr=nr, k=k, foto=fp[0], az=az, R=R, C=C, **({"beleg": "kanten"} if nr in gehoben else {}),          # M1d: Messgeraet-Kennung im Finder
                      **({"klasse_quelle": "nachtrag"} if nr in nachgetragen else {})))                                    # KET195: Klasse aus dem Zusatz-Netz
    import eingabe_zaehlung as EZ
    au = os.path.join(od, "audit")
    EZ.lade(len(alle) - len(andere_klasse), len(L), "fotokanten_tor.kameras_waehlen", audit=au, was="Kameras",
            grund=f"ohne Klasse {len(unbewertet)} (sfm_guete nie bewertet; davon 'ungeprueft' {len(ungeprueft)}: kamera_verfeinern, Wandpunkte mit Eigenbezug), "
                  f"Klassenmass {'winkel' if __import__('kamera_sfm_guete').winkel_an() else 'pixel'}, ohne Foto {len(ohne_foto)}; Finder-Kameraquelle"
                  + (f"; Klasse nachgetragen {len(nachgetragen)} (Zusatz-Netz, klasse_nachtrag)" if nachgetragen else "")
                  + (f"; {len(gehoben)} per Kantenbeleg zugelassen (kamera_kanten_guete)" if kg else ""), leer_rot=bool(alle))
    EZ.lade(len(alle), len(alle) - len(andere_klasse), "fotokanten_tor.kameras_waehlen.klasse", audit=au, was="Kameras", art="vorfilter", schwelle=1.0,
            grund=f"Klasse nicht in {list(gute)} (bewusster Filter, nur gezaehlt)", leer_rot=False)
    sek = {}
    for c in L: sek.setdefault(int(c["az"] // 30), []).append(c)
    for s in sek: sek[s].sort(key=lambda c: c["nr"])
    if teil in ("a", "b"):
        for s in sek: sek[s] = sek[s][(0 if teil == "a" else 1)::2]
    aus = []; i = 0
    while len(aus) < n and any(sek.values()):
        for s in sorted(sek):
            if sek[s] and len(aus) < n:
                # gleichmaessig im Sektor ziehen (nicht nur die ersten Namen): Schritt = Sektorgroesse / Anteil
                j = (i * 7919) % len(sek[s]); aus.append(sek[s].pop(j))
        i += 1
    return aus, len(L)


def himmel_dirs(od, extra=None):
    return [os.path.join(od, "audit", "himmel_cache")] + ([extra] if extra else [])


def himmel_laden(dirs, nr, W0, H0):
    """Himmelsmaske aus dem Cache (foto_pick.himmel, haengt nur vom Foto ab; Format wie dach_aus_fotos: umriss_<foto>.png, <foto>.kein = keine plausible).
    Rueckgabe bool in Originalgroesse, None (keine) oder 'fehlt' (noch nie gerechnet)."""
    for d in dirs:
        p = os.path.join(d, f"umriss_{nr}.png")
        if os.path.exists(p):
            mk = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
            if mk is not None: return cv2.resize(mk, (W0, H0), interpolation=cv2.INTER_NEAREST) > 127
    kein = os.path.exists(os.path.join(dirs[-1], f"{nr}.kein"))                           # nur der Schreib-Cache zaehlt (dort lief die Filmrand-Wiederholung)
    return None if kein else "fehlt"


def himmel_rechnen(fotos, aus_dir):
    """Fehlende Himmelsmasken rechnen (eigener Prozess, weil foto_pick.himmel torch laedt). Wie dach_aus_fotos.himmel_laden (laengste Seite 1600 px),
    zusaetzlich: scheitert die Plausibilitaet an einem schwarzen Filmrand (Dias 'online2_orig__od_*': oberer Bildrand schwarz statt Himmel), wird der
    helle Bildbereich ausgeschnitten und dort erneut gesucht; der Rand gilt als Nicht-Himmel."""
    import foto_pick as FP
    os.makedirs(aus_dir, exist_ok=True); n_ok = 0
    for nr, fp in fotos:
        im = cv2.imread(fp)
        if im is None: continue
        s = min(1.0, 1600.0 / max(im.shape[:2])); ims = cv2.resize(im, (int(im.shape[1] * s), int(im.shape[0] * s)), interpolation=cv2.INTER_AREA)
        sk = None
        try: sk = FP.himmel(ims)
        except (Exception, SystemExit):
            g = cv2.cvtColor(ims, cv2.COLOR_BGR2GRAY); hell = g > 40
            zr = np.flatnonzero(hell.mean(1) > 0.6); sr = np.flatnonzero(hell.mean(0) > 0.6)
            y0, y1, x0, x1 = (zr[0] + 5, zr[-1] - 5, sr[0] + 5, sr[-1] - 5) if len(zr) and len(sr) else (0, 0, 0, 0)
            if y1 - y0 > 0.5 * g.shape[0] and x1 - x0 > 0.5 * g.shape[1]:                  # nur echter Rand, kein schmaler Streifen
                try:
                    sub = FP.himmel(ims[y0:y1, x0:x1]); sk = np.zeros(g.shape, bool); sk[y0:y1, x0:x1] = sub
                except (Exception, SystemExit): sk = None
        if sk is None: open(os.path.join(aus_dir, f"{nr}.kein"), "w").write("keine plausible Himmelsmaske (auch nicht ohne Filmrand)\n"); continue
        cv2.imwrite(os.path.join(aus_dir, f"umriss_{nr}.png"), (sk * 255).astype(np.uint8)); n_ok += 1
    print(f"  Himmelsmasken neu: {n_ok}/{len(fotos)} -> {aus_dir}", flush=True)


# ---------------------------------------------------------------- Rendern + Messen je Kamera
def strahlen(R, t, f, cx, cy, W, H):
    u, v = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    d_c = np.stack([(u - cx) / f, (v - cy) / f, np.ones_like(u)], -1).reshape(-1, 3)
    d_w = d_c @ R; d_w /= np.linalg.norm(d_w, axis=1, keepdims=True)
    C = -R.T @ t; return np.broadcast_to(C, d_w.shape).copy(), d_w, d_c


def otsu_canny(gray):
    g = cv2.GaussianBlur(gray, (0, 0), 1.2)
    hi, _ = cv2.threshold(cv2.convertScaleAbs(cv2.Laplacian(g, cv2.CV_16S)), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    hi = float(np.clip(hi * 3, 30, 200)); e = cv2.Canny(g, 0.4 * hi, hi) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(e.astype(np.uint8), connectivity=8)
    return np.isin(lab, np.nonzero(st[:, cv2.CC_STAT_AREA] >= 8)[0][1:]) & e


def _gruppen_kasten(g, P):
    """Je Gruppe Min/Max der Trefferpunkte (5./95. Perzentil wuerde mehr kosten; Ausreisser stoeren nur die Zonenvereinigung)."""
    o = np.argsort(g, kind="stable"); gs = g[o]; Ps = P[o]; cut = np.flatnonzero(np.diff(gs)) + 1
    st = np.r_[0, cut]; return gs[st], np.minimum.reduceat(Ps, st, axis=0), np.maximum.reduceat(Ps, st, axis=0)


def messen_kamera(cam, mesh, ray, fkl, versatz, mitte, z_m, quer_m, kasten, hdirs, breite, kappe_m, min_cos=0.15, sprung_rel=0.03, knick_grad=30.0):
    """Eine Kamera: Rueckgabe (dict gruppe -> {mass: [n, median_cm, liste]}, bildinfo fuer Heatmap) oder (None, grund)."""
    k = cam["k"]; W0, H0 = int(k["bild"][0]), int(k["bild"][1]); s = breite / max(W0, H0); W, H = int(round(W0 * s)), int(round(H0 * s))
    f = float(k["f_px"]) * s; cx = float(k.get("cx", W0 / 2)) * s; cy = float(k.get("cy", H0 / 2)) * s; k1 = float(k.get("k1") or 0.0)
    im = cv2.imread(cam["foto"])
    if im is None: return None, "Foto nicht lesbar"
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA); Km = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]])
    if k1: im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
    sky = himmel_laden(hdirs, cam["nr"], W0, H0)
    if isinstance(sky, str): sky = None
    if sky is not None:
        sky = cv2.resize(sky.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST)
        if k1: sky = cv2.undistort(sky, Km, np.array([k1, 0, 0, 0], float), None, Km)
        sky = sky > 0
    R = cam["R"]; t = np.array(k["t"], float) + R @ np.zeros(3)
    O, D, Dc = strahlen(R, t, f, cx, cy, W, H)
    fid = ray.intersects_first(O, D).reshape(H, W)
    hit = fid >= 0
    if hit.sum() < 2000: return None, "Modell kaum im Bild"
    Fn = np.asarray(mesh.face_normals); V0 = np.asarray(mesh.triangles[:, 0])
    fh = fid[hit]; Dh = D.reshape(H, W, 3)[hit]; Oh = O[0]
    nn = Fn[fh]; den = (Dh * nn).sum(1); den[np.abs(den) < 1e-9] = 1e-9
    tw = ((V0[fh] - Oh) * nn).sum(1) / den
    depth = np.full((H, W), np.nan); depth[hit] = tw * Dc.reshape(H, W, 3)[hit][:, 2] / np.linalg.norm(Dc.reshape(H, W, 3)[hit], axis=1)
    cosv = np.zeros((H, W)); cosv[hit] = np.abs(den)
    nrm = np.zeros((H, W, 3)); nrm[hit] = nn * -np.sign(den)[:, None]
    Ph = Oh + tw[:, None] * Dh - versatz                                                    # Trefferpunkt im Modellrahmen (ohne Kamera-/Nullkontroll-Verschiebung)
    G = np.full((H, W), -1, np.int64); G[hit] = gk = gruppen_schluessel(Ph, mitte, z_m, quer_m)
    for g_, p_lo, p_hi in zip(*_gruppen_kasten(gk, Ph)):
        k0 = kasten.setdefault(int(g_), [p_lo.copy(), p_hi.copy(), np.zeros(9)]); np.minimum(k0[0], p_lo, out=k0[0]); np.maximum(k0[1], p_hi, out=k0[1])
    u_, inv_ = np.unique(gk, return_inverse=True); kz = np.zeros((len(u_), 9)); np.add.at(kz, (inv_, fkl[fh].astype(np.int64)), 1)
    for g_, z_ in zip(u_, kz): kasten[int(g_)][2] += z_                                           # Flaechenklassen-Anteile je Zelle (nur fuer den Namen)
    # Modellkanten (Besitzer = vorderes Pixel)
    ms = np.zeros((H, W), bool); mi = np.zeros((H, W), bool)
    dz = np.nan_to_num(depth, nan=1e9); ck = math.cos(math.radians(knick_grad))
    for dy, dx in ((0, 1), (1, 0)):
        a = (slice(0, H - dy), slice(0, W - dx)); b = (slice(dy, H), slice(dx, W))
        ha, hb = hit[a], hit[b]
        ms[a] |= ha & ~hb; ms[b] |= hb & ~ha                                               # Umriss gegen leer
        both = ha & hb; da, db = dz[a], dz[b]
        spr = both & (np.abs(da - db) > sprung_rel * np.minimum(da, db))
        vorn_a = spr & (da < db); vorn_b = spr & (db <= da)
        mi[a] |= vorn_a; mi[b] |= vorn_b                                                   # Tiefensprung (Teil vor Teil) = innere Kante gegen Canny; Umriss nur gegen leer
        kn = both & ~spr & ((nrm[a] * nrm[b]).sum(2) < ck)
        mi[a] |= kn & (da <= db); mi[b] |= kn & (db < da)
    rand = np.zeros((H, W), bool); rand[:3, :] = rand[-3:, :] = True; rand[:, :3] = rand[:, -3:] = True
    gut = hit & (cosv >= min_cos) & ~rand
    mi &= gut & ~ms; ms &= hit & ~rand
    fe = otsu_canny(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    dt_fe = cv2.distanceTransform((~fe).astype(np.uint8), cv2.DIST_L2, 5)
    mpp = np.where(hit, np.nan_to_num(depth, nan=1.0) / f, 0.0)                             # Meter je Pixel am Modellpunkt
    cap_px = np.where(hit, kappe_m / np.maximum(mpp, 1e-6), 0)
    erg = {}
    def add(g_arr, px_arr, m_arr, mass):
        """Je Gruppe Pixelabstand (Urteil) und cm (Bericht = px x Meter je Pixel x 100) speichern."""
        if len(g_arr) == 0: return
        o = np.argsort(g_arr, kind="stable"); g_s = g_arr[o]; c_s = np.stack([px_arr[o], px_arr[o] * m_arr[o] * 100]); cut = np.flatnonzero(np.diff(g_s)) + 1
        for gs, cs in zip(np.split(g_s, cut), np.split(c_s, cut, axis=1)):
            erg.setdefault(int(gs[0]), {})[mass] = cs
    yy, xx = np.nonzero(mi); px = np.minimum(dt_fe[yy, xx], cap_px[yy, xx]); add(G[yy, xx], px, mpp[yy, xx], "kanten_cm")
    bild = dict(W=W, H=H, im=im, G=G, k=(yy, xx, px))
    if sky is not None and sky.mean() > 0.01:
        # Fotoseite bereinigen (nur Foto + Lage des Bildes, keine Modellform): duenne Nicht-Himmel-Strukturen (Leitungen, Wolkenraender) per Oeffnen weg,
        # dann nur Nicht-Himmel-Bloecke, die den Bildrand unten/seitlich beruehren (Gebaeude stehen auf dem Boden; Wolkeninseln/Kabelreste nicht).
        ns = cv2.morphologyEx((~sky).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        n_, lab_, st_, _ = cv2.connectedComponentsWithStats(ns, connectivity=4)
        unten = set(np.unique(lab_[-2:, :])) | set(np.flatnonzero(st_[:, cv2.CC_STAT_AREA] >= 0.02 * H * W)); unten.discard(0)   # Boden beruehrt oder gross
        sky = ~np.isin(lab_, list(unten))
        fs = cv2.dilate(sky.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~sky   # Fotoumriss = Nicht-Himmel neben Himmel
        dt_fs = cv2.distanceTransform((~fs).astype(np.uint8), cv2.DIST_L2, 5)
        # (a) UEBERSTAND (umriss_cm): Modellumriss gegen leer, an dem das Foto aussen HIMMEL zeigt (sonst Baum/Nachbarhaus dahinter = nicht beurteilbar);
        #     Abstand zum Fotoumriss = wie weit das Modell in den Himmel ragt (Krempe, zu breites Dach).
        aussen_himmel = cv2.dilate((sky & ~hit).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)
        yy, xx = np.nonzero(ms & aussen_himmel); px = np.minimum(dt_fs[yy, xx], cap_px[yy, xx])
        add(G[yy, xx], px, mpp[yy, xx], "umriss_cm"); bild["u"] = (yy, xx, px)
        # (b) FEHLENDE HOEHE (fehlt_cm): Fotoumriss UEBER dem naechsten Modellumriss (im Bild oben, ueberwiegend senkrechter Versatz) - Helm/Dach zu niedrig
        #     oder zu stumpf. Seitliche Fotoumrisse (Baeume, Nachbarhaeuser neben dem Bau) zaehlen nicht.
        if ms.any():
            dt_ms, lab = cv2.distanceTransformWithLabels((~ms).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            ly, lx = np.nonzero(ms); nl = lab.max() + 1
            lg = np.zeros(nl, np.int64) - 1; lm = np.zeros(nl); lyy = np.zeros(nl); lxx = np.zeros(nl)
            k_ = lab[ly, lx]; lg[k_] = G[ly, lx]; lm[k_] = mpp[ly, lx]; lyy[k_] = ly; lxx[k_] = lx
            fy, fx = np.nonzero(fs & ~rand & ~hit); L_ = lab[fy, fx]; mp = lm[L_]; cp = kappe_m / np.maximum(mp, 1e-6)
            dvy = lyy[L_] - fy; dvx = np.abs(lxx[L_] - fx)
            ok = (lg[L_] >= 0) & (dt_ms[fy, fx] <= 2 * cp) & (dvy > 0) & (dvy >= 2 * dvx)
            px = np.minimum(dt_ms[fy, fx][ok], cp[ok])
            add(lg[L_][ok], px, mp[ok], "fehlt_cm"); bild["fehlt"] = (fy[ok], fx[ok], px)
        # (c) LUECKE (luecke_cm): Modell leer, Foto zeigt Bauwerk (kein Himmel), und senkrecht darueber UND darunter ist Modell - z. B. Spalt unter einer
        #     schwebenden Laterne. Mass = senkrechte Spalthoehe, der Gruppe des naechsten Modellpixels zugeschrieben.
        ob = np.maximum.accumulate(hit, axis=0); un = np.maximum.accumulate(hit[::-1], axis=0)[::-1]
        lu = ~hit & ob & un & ~sky & ~rand
        if lu.any():
            dt_h, labh = cv2.distanceTransformWithLabels((~hit).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
            hy, hx = np.nonzero(hit); nl = labh.max() + 1; hg = np.zeros(nl, np.int64) - 1; hm = np.zeros(nl)
            hg[labh[hy, hx]] = G[hy, hx]; hm[labh[hy, hx]] = mpp[hy, hx]
            qy, qx = np.nonzero(lu); L_ = labh[qy, qx]; mp = hm[L_]; cp = kappe_m / np.maximum(mp, 1e-6)
            up = np.zeros((H, W), np.int32); dn = np.zeros((H, W), np.int32)             # senkrechte Spalthoehe je Pixel (Lauflaenge der Luecke in der Spalte)
            for y in range(1, H): up[y] = (up[y - 1] + 1) * lu[y]
            for y in range(H - 2, -1, -1): dn[y] = (dn[y + 1] + 1) * lu[y]
            hoehe = (up + dn - 1)[qy, qx]
            ok = hg[L_] >= 0; px = np.minimum(hoehe[ok], cp[ok])
            add(hg[L_][ok], px, mp[ok], "luecke_cm"); bild["luecke"] = (qy[ok], qx[ok], px)
    bild["sky"] = sky
    return erg, bild


# ---------------------------------------------------------------- Urteil
def robust_schwelle(werte, gewichte=None):
    w = np.asarray([v for v in werte if v is not None and np.isfinite(v)], float)
    if len(w) < 5: return None, None, None
    med = float(np.median(w)); mad = float(np.median(np.abs(w - med))) * 1.4826
    return med + 3 * mad, med, mad


def stl_laden(p, massstab):
    """Binaer-STL sparsam laden (ohne Eckpunkt-Verschmelzung; 3,5 Mio Dreiecke ~1 GB statt 2 GB mit trimesh.load). ASCII-STL ueber trimesh."""
    import trimesh
    with open(p, "rb") as fh:
        fh.seek(80); n = int(np.frombuffer(fh.read(4), np.uint32)[0])
    if os.path.getsize(p) == 84 + 50 * n:
        dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        T = np.fromfile(p, dtype=dt, offset=84, count=n)["v"].astype(np.float64).reshape(-1, 3) * massstab
        return trimesh.Trimesh(vertices=T, faces=np.arange(len(T), dtype=np.int64).reshape(-1, 3), process=False, validate=False)
    m = trimesh.load(p, force="mesh"); m.apply_scale(massstab); return m


def lauf(a):
    import trimesh
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    t0 = time.time()
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp)
    root = a.root or os.path.dirname(os.path.dirname(od))
    konv = {k: v for k, v in (obj.get("seiten_konvention") or {}).items() if k in ("+x", "-x", "+y", "-y")}
    stl = a.stl or os.path.join(root, obj["stl"])
    kams, n_alle = kameras_waehlen(objp, obj, root, a.kameras, a.kam_teil)
    if not kams: print("KEIN URTEIL: keine registrierten Kameras mit Foto"); return RC_KEIN, None
    hdirs = himmel_dirs(od, a.himmel_dir)
    fehlt = [(c["nr"], c["foto"]) for c in kams if isinstance(himmel_laden(hdirs, c["nr"], 4, 4), str)]
    if fehlt:                                                                                # eigener Prozess (torch), bevor das grosse Netz geladen ist
        lst = os.path.join(a.himmel_dir or hdirs[0], ".fehlt_%d.json" % os.getpid()); os.makedirs(os.path.dirname(lst), exist_ok=True); json.dump(fehlt, open(lst, "w"))
        subprocess.run([sys.executable, "-I", os.path.abspath(__file__), "--nur_himmel", lst, a.himmel_dir or hdirs[0]], check=False); os.remove(lst)
    mesh = stl_laden(stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation([-c[0], -c[1], -mesh.bounds[0, 2]])
    fkl = flaechenklasse(mesh)                                                                # Klasse je Dreieck VOR jeder Verschiebung
    rw = obj.get("rahmen_wand") or {}
    mitte = np.array([0.5 * (rw["u0"] + rw["u1"]), 0.5 * (rw["v0"] + rw["v1"])]) if all(k in rw for k in ("u0", "u1", "v0", "v1")) else 0.5 * (mesh.bounds[0, :2] + mesh.bounds[1, :2])
    rv = np.asarray(kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float); versatz = rv + np.asarray(a.verschieben, float)
    mesh.apply_translation(versatz)
    ray = RayMeshIntersector(mesh)
    print(f"fotokanten_tor: {os.path.basename(stl)} {len(mesh.faces)} Dreiecke, {len(kams)}/{n_alle} Kameras, Laden {time.time() - t0:.0f} s", flush=True)
    je = {}; bilder = {}; benutzt = []; kasten = {}
    for cam in kams:
        if np.linalg.norm(np.asarray(cam["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - rv) > 1e-6: continue
        erg, bild = messen_kamera(cam, mesh, ray, fkl, versatz, mitte, a.z_m, a.quer_m, kasten, hdirs, a.breite, a.kappe_m)
        if erg is None: continue
        benutzt.append(cam["nr"])
        for g, d in erg.items():
            for mass, arr in d.items():
                if arr.shape[1] >= a.min_px: je.setdefault(g, {}).setdefault(mass, {})[cam["nr"]] = [round(float(np.median(arr[0])), 2), round(float(np.median(arr[1])), 2)]
        if a.bilder: bilder[cam["nr"]] = bild
    print(f"  gemessen {len(benutzt)} Kameras in {time.time() - t0:.0f} s", flush=True)
    # Gruppenwerte
    gruppen = {}; g2name = {}
    for g, d in je.items():
        e = gruppe_info(g, konv, a.z_m, a.quer_m, kasten[g][2]); g2name[g] = e["name"]; e["masse"] = {}
        e["kasten"] = [np.round(kasten[g][0], 2).tolist(), np.round(kasten[g][1], 2).tolist()]
        for mass, kd in d.items():
            if len(kd) < a.min_kam: continue
            v = np.array(list(kd.values()))                                                  # Spalte 0 = px (Urteil), 1 = cm (Bericht)
            e["masse"][mass] = dict(wert_px=round(float(np.median(v[:, 0])), 2), wert=round(float(np.median(v[:, 1])), 1), n_kam=len(v),
                                    q25_px=round(float(np.percentile(v[:, 0], 25)), 2), q75_px=round(float(np.percentile(v[:, 0], 75)), 2), kams=kd)
        if e["masse"]: gruppen[e["name"]] = e
    # Schwelle: Bestwert-Datei (Referenzstand) oder Wandgruppen dieses Stands
    best = json.load(open(a.best)) if a.best and os.path.exists(a.best) else {}
    schw = {}; herk = {}
    for mass in MASSE:
        if (best.get("schwelle") or {}).get(mass) and not a.schwelle_setzen:
            schw[mass] = best["schwelle"][mass]["wert"]; herk[mass] = best["schwelle"][mass]; continue
        ref = [e["masse"][mass]["wert_px"] for e in gruppen.values() if e["klasse"] == "Wand" and mass in e["masse"]]; wer = "Wandgruppen"
        if len(ref) < 10:                                                                    # zu wenige Wandgruppen mit diesem Mass -> alle Gruppen (robust: Median/MAD)
            ref = [e["masse"][mass]["wert_px"] for e in gruppen.values() if mass in e["masse"]]; wer = "alle Gruppen (weniger als 10 Wandgruppen)"
        s_, med, mad = robust_schwelle(ref)
        if s_ is not None:
            s_ = max(s_, 1.0)                                                                # Untergrenze 1 px = Rasterauflösung (Distanztransformation)
            schw[mass] = round(s_, 2); herk[mass] = dict(wert=round(s_, 2), einheit="px (Arbeitsbild --breite)", breite=a.breite, median=round(med, 2), mad=round(mad, 2), n_gruppen=len(ref), bezug=wer,
                                                          herleitung=f"Median + 3 x 1,4826 x MAD der {wer}", stl=os.path.basename(stl), lauf=a.lauf, quelle="dieser Lauf")
    # Ratsche: je Zelle und Mass gepaart ueber dieselben Kameras (px). RUECKSCHRITT, wenn mean(neu - best) > 2 x Standardfehler (Kamera-Rauschen) UND
    # > Mindest-Effekt (Streuung der guten Wandzellen des Bezugsstands) - keine Handschwelle.
    rueck = []; paare = []; boden = {}
    if best.get("gruppen"):
        for name, e in gruppen.items():
            b = best["gruppen"].get(name)
            if not b: continue
            for mass, r in e["masse"].items():
                bm = (b.get("masse") or {}).get(mass)
                if not bm: continue
                gem = [k_ for k_ in r["kams"] if k_ in bm["kams"]]
                if len(gem) < a.min_kam: continue
                d = np.array([r["kams"][k_][0] - bm["kams"][k_][0] for k_ in gem]); se = d.std(ddof=1) / math.sqrt(len(d)) if len(d) > 1 else 0
                dcm = float(np.mean([r["kams"][k_][1] - bm["kams"][k_][1] for k_ in gem]))
                paare.append((name, mass, e["klasse"], float(d.mean()), float(se), dcm, len(gem), bm, b.get("herkunft")))
        for mass in MASSE:                                                                   # Mindest-Effekt = Streuung (1,4826 x MAD) der guten Teile (Wandzellen)
            sm = (best.get("schwelle") or {}).get(mass) or herk.get(mass)                      # des Bezugsstands - nicht aus dem Vergleich selbst (eine globale
            if sm and sm.get("mad") is not None:                                            # Verschiebung wuerde ihn sonst mitverschieben, Nullkontrolle 0,25 m)
                boden[mass] = dict(boden_px=round(max(float(sm["mad"]), 0.25), 2), quelle="1,4826 x MAD der " + str(sm.get("bezug", "Wandgruppen")) + " des Bezugsstands (mind. 0,25 px Rasterfehler)")
        for name, mass, kl, dm, se, dcm, n, bm, her in paare:
            bo = boden.get(mass)
            if bo and dm > 2 * se and dm > bo["boden_px"]:
                rueck.append(dict(gruppe=name, klasse=kl, mass=mass, best=bm["wert"], neu=gruppen[name]["masse"][mass]["wert"], diff_px=round(dm, 2), diff_cm=round(dcm, 1),
                                  se_px=round(se, 2), n=n, boden_px=bo["boden_px"], best_herkunft=her))
        rueck.sort(key=lambda r_: -r_["diff_px"])
    gepaart = {(p[0], p[1]): any(r_["gruppe"] == p[0] and r_["mass"] == p[1] for r_ in rueck) for p in paare}   # (Zelle, Mass) -> gepaart schlechter?
    # rote Gruppen
    rot = []
    for name, e in gruppen.items():
        e["urteil"] = "gruen"; e["rot_masse"] = []
        for mass, r in e["masse"].items():
            s_ = schw.get(mass)
            if s_ is None: continue
            ant = float(np.mean([x[0] > s_ for x in r["kams"].values()]))
            r["anteil_ueber"] = round(ant, 2)
            if r["wert_px"] > s_ and ant >= 0.5:
                # Bezug vorhanden (Massstab/Bestwert misst dieselbe Zelle an denselben Fotos): nur ROT, wenn die Zelle auch gepaart schlechter ist - sonst
                # ist die Abweichung ein Messartefakt, das der Bezug genauso hat (Baum vor der Wand, Himmelsmaske, Kamera); Vermerk statt Rot.
                if (name, mass) in gepaart and not gepaart[(name, mass)]: r["wie_bezug"] = True; continue
                e["rot_masse"].append(mass)
        if e["rot_masse"]: e["urteil"] = "ROT"; rot.append(name)
    # Zonen = beruehrende rote Gruppen
    zonen = []; frei = set(rot)
    def nah(a_, b_, tol=0.6):
        A, B = gruppen[a_]["kasten"], gruppen[b_]["kasten"]
        return all(A[0][i] - tol <= B[1][i] and B[0][i] - tol <= A[1][i] for i in range(3))
    while frei:
        s0 = frei.pop(); z = [s0]; q = [s0]
        while q:
            x = q.pop(); nb = [y for y in frei if nah(x, y)]
            for y in nb: frei.discard(y); z.append(y); q.append(y)
        lo = np.min([gruppen[g]["kasten"][0] for g in z], 0); hi = np.max([gruppen[g]["kasten"][1] for g in z], 0)
        kl = {}
        for g in z:
            kn = gruppen[g]["klasse"] + ("_" + gruppen[g]["seite"] if gruppen[g]["seite"] else ""); kl[kn] = kl.get(kn, 0) + 1
        wmax = {m_: round(max(gruppen[g]["masse"][m_]["wert"] for g in z if m_ in gruppen[g]["masse"]), 1) for m_ in MASSE if any(m_ in gruppen[g]["masse"] for g in z)}
        wmed = {m_: round(float(np.median([gruppen[g]["masse"][m_]["wert"] for g in z if m_ in gruppen[g]["masse"]])), 1) for m_ in MASSE if any(m_ in gruppen[g]["masse"] for g in z)}
        hauptkl = "+".join(k_ for k_, _ in sorted(kl.items(), key=lambda kv: -kv[1])[:4])
        schwere = sum(max((gruppen[g]["masse"][m_]["wert_px"] / schw[m_] for m_ in gruppen[g]["rot_masse"]), default=0) for g in z)
        zonen.append(dict(name=f"{hauptkl} z{lo[2]:.1f}-{hi[2]:.1f}", gruppen=sorted(z), kasten=[lo.round(2).tolist(), hi.round(2).tolist()],
                          median_cm=wmed, max_cm=wmax, schwere=round(schwere, 2)))
    zonen.sort(key=lambda z_: -z_["schwere"])                                                # Summe (Wert/Schwelle) ueber die roten Gruppen
    erg = dict(werkzeug="fotokanten_tor.py", stl=stl, lauf=a.lauf, verschieben=a.verschieben, kameras=benutzt, kam_teil=a.kam_teil, n_gruppen=len(gruppen),
               schwelle=herk, rot=sorted(rot), zonen=zonen, rueckschritt=rueck, ratsche_boden=boden, gruppen=gruppen, rechenzeit_s=round(time.time() - t0, 1))
    # Bilder
    if a.bilder and bilder:
        os.makedirs(a.bilder, exist_ok=True); erg["bilder"] = heatmaps(bilder, g2name, gruppen, zonen, schw, a.bilder, a.lauf or "lauf", a.bild_kams)
    return erg, (zonen, rueck)


def farbe(cm, s):
    """BGR: gruen bis zur Schwelle, gelb bei 1,5 x, rot ab 2 x Schwelle."""
    x = np.clip((cm - s) / max(s, 1e-6), 0, 1) if s else np.zeros_like(cm)
    return np.stack([0 * x, 255 * np.clip(2 - 2 * x, 0, 1), 255 * np.clip(2 * x, 0, 1)], -1).astype(np.uint8)


def heatmaps(bilder, g2name, gruppen, zonen, schw, d, lauf, bild_kams=None):
    """Je Zone die 3 Kameras mit den meisten Zonenpixeln: Foto abgedunkelt, Modellkanten gruen (<= Schwelle) .. rot (>= 2 x Schwelle), Zonenpixel gelb umrahmt,
    Fotoumriss-Luecken (fehlende Form) magenta. Dazu eine Uebersicht ueber alle Kameras."""
    name2g = {n: g for g, n in g2name.items()}; pfade = []
    def zeichne(nr, b, zgr=None, titel=""):
        im = (b["im"] * 0.45).astype(np.uint8)
        if b.get("sky") is not None:
            sk = b["sky"]; rr = cv2.dilate(sk.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & ~sk; im[rr] = (255, 200, 0)   # Fotoumriss hellblau
        for key, mass in (("k", "kanten_cm"), ("u", "umriss_cm")):                                  # Modellkanten gruen..rot nach eigener Schwelle
            if key in b and schw.get(mass):
                yy, xx, cm = b[key]; im[yy, xx] = farbe(cm, schw[mass])
        for key, mass, col in (("fehlt", "fehlt_cm", (255, 0, 255)), ("luecke", "luecke_cm", (0, 128, 255))):   # fehlende Form magenta, Luecke orange
            if key in b and schw.get(mass):
                yy, xx, cm = b[key]; sel = cm > schw[mass]; im[yy[sel], xx[sel]] = col
        if zgr is not None:
            zm = np.isin(b["G"], list(zgr)).astype(np.uint8)
            if zm.any():
                cnts, _ = cv2.findContours(cv2.dilate(zm, np.ones((5, 5), np.uint8)), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(im, cnts, -1, (0, 255, 255), 2)
        cv2.putText(im, f"{nr} {titel}"[:90], (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2); return im
    for zi, z in enumerate(zonen[:8]):
        zg = {name2g[g] for g in z["gruppen"] if g in name2g}
        rang = sorted(bilder, key=lambda nr: -int(np.isin(bilder[nr]["G"], list(zg)).sum()))[:3]
        kacheln = [cv2.resize(zeichne(nr, bilder[nr], zg, f"ROT {z['name']} {z['median_cm']}"), (640, int(640 * bilder[nr]["H"] / bilder[nr]["W"]))) for nr in rang]
        hmax = max(k.shape[0] for k in kacheln); kacheln = [cv2.copyMakeBorder(k, 0, hmax - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in kacheln]
        p = os.path.join(d, f"fotokanten_zone{zi + 1}_{lauf}.jpg"); cv2.imwrite(p, np.hstack(kacheln), [cv2.IMWRITE_JPEG_QUALITY, 85]); pfade.append(p)
    for nr in (bild_kams or []):                                                            # feste Kameras (Vergleich zweier Staende): Ausschnitt um das Modell
        if nr not in bilder: continue
        b = bilder[nr]; ys, xs = np.nonzero(b["G"] >= 0); im = zeichne(nr, b, None, lauf)
        if len(ys):
            my, mx = int(0.08 * (ys.max() - ys.min())) + 20, int(0.08 * (xs.max() - xs.min())) + 20
            im = im[max(0, ys.min() - my):ys.max() + my, max(0, xs.min() - mx):xs.max() + mx]
            cv2.putText(im, f"{nr} {lauf}"[:60], (6, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        p = os.path.join(d, f"fotokanten_kam_{nr}_{lauf}.jpg"); cv2.imwrite(p, im, [cv2.IMWRITE_JPEG_QUALITY, 90]); pfade.append(p)
    nrs = sorted(bilder)[:12]; kl =[cv2.resize(zeichne(nr, bilder[nr]), (400, int(400 * bilder[nr]["H"] / bilder[nr]["W"]))) for nr in nrs]
    if kl:
        hmax = max(k.shape[0] for k in kl); kl = [cv2.copyMakeBorder(k, 0, hmax - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in kl]
        while len(kl) % 4: kl.append(np.zeros_like(kl[0]))
        p = os.path.join(d, f"fotokanten_uebersicht_{lauf}.jpg"); cv2.imwrite(p, np.vstack([np.hstack(kl[i:i + 4]) for i in range(0, len(kl), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 80]); pfade.append(p)
    return pfade


def git_commit(pfad):
    try: return subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(pfad)), "rev-parse", "--short", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception: return None


def stl_kennung(p):
    s = os.stat(p); return hashlib.sha256(f"{os.path.basename(p)}{s.st_size}{s.st_mtime_ns}".encode()).hexdigest()[:12]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["--nur_himmel"]:                                                        # Unterprozess: fehlende Himmelsmasken
        himmel_rechnen(json.load(open(argv[1])), argv[2]); return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--himmel_dir", help="zusaetzlicher Himmelsmasken-Cache (lesen + fehlende schreiben); Standard: audit/himmel_cache des Objekts")
    ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--root", help="Repo-Wurzel mit daten/ (Standard: zwei Ebenen ueber modelle/<obj>)")
    ap.add_argument("--aus"); ap.add_argument("--bilder"); ap.add_argument("--best", help="Bestwert-Datei (Ratsche + Schwelle mit Herkunft)")
    ap.add_argument("--kameras", type=int, default=60); ap.add_argument("--kam_teil", choices=["a", "b"]); ap.add_argument("--breite", type=int, default=960)
    ap.add_argument("--kappe_m", type=float, default=1.5); ap.add_argument("--min_px", type=int, default=12); ap.add_argument("--min_kam", type=int, default=3)
    ap.add_argument("--z_m", type=float, default=2.5); ap.add_argument("--quer_m", type=float, default=4.0)
    ap.add_argument("--verschieben", type=lambda s: [float(x) for x in s.split(",")], default=[0.0, 0.0, 0.0], help="Nullkontrolle: Modell um dx,dy,dz m verschieben")
    ap.add_argument("--schwelle_setzen", action="store_true", help="Schwelle aus den Wandgruppen DIESES Stands in --best schreiben (Referenzstand)")
    ap.add_argument("--fortschreiben", action="store_true", help="Bestwerte uebernehmen, wenn keine Gruppe schlechter ist")
    ap.add_argument("--bild_kams", nargs="*", help="zusaetzlich je Kamera ein Ausschnittbild (Vergleich zweier Staende)")
    ap.add_argument("--lauf", default=""); a = ap.parse_args(argv)
    erg, zr = lauf(a)
    if erg is RC_KEIN or zr is None: return RC_KEIN
    zonen, rueck = zr
    if a.aus:
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(erg, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print(f"  Schwellen: " + ", ".join(f"{m} {v['wert']} px ({v.get('quelle', v.get('lauf', ''))})" for m, v in erg["schwelle"].items()))
    if a.best and (a.schwelle_setzen or a.fortschreiben):
        best = json.load(open(a.best)) if os.path.exists(a.best) else {}
        if a.schwelle_setzen:
            best["schwelle"] = {m: dict(v, quelle="Referenzstand", commit=git_commit(__file__)) for m, v in erg["schwelle"].items()}
        if a.fortschreiben and not rueck:
            her = dict(lauf=a.lauf, commit=git_commit(__file__), stl=os.path.basename(erg["stl"]), stl_kennung=stl_kennung(erg["stl"]), zeit=time.strftime("%Y-%m-%d %H:%M"))
            G = best.setdefault("gruppen", {})
            for name, e in erg["gruppen"].items():
                b = G.setdefault(name, {"masse": {}})
                for mass, r in e["masse"].items():
                    bm = b["masse"].get(mass)
                    if bm is None or r["wert_px"] <= bm["wert_px"]: b["masse"][mass] = dict(wert=r["wert"], wert_px=r["wert_px"], kams=r["kams"]); b["herkunft"] = her
        json.dump(best, open(a.best, "w"), indent=1, ensure_ascii=False)
    for z in zonen:
        print(f"  ROT Zone '{z['name']}': {len(z["gruppen"])} Gruppen, Schwere {z["schwere"]}, Median {z['median_cm']} cm, max {z['max_cm']} cm")
    for r in rueck:
        print(f"  RUECKSCHRITT {r['gruppe']} {r['mass']}: {r['best']} -> {r['neu']} cm (gepaart +{r['diff_px']} px +- {r['se_px']}, ~{r['diff_cm']} cm, n={r['n']})")
    for p in erg.get("bilder", []): print("  Bild:", p)
    print(f"  Rechenzeit {erg['rechenzeit_s']} s")
    if rueck: print(f"FOTOKANTEN RUECKSCHRITT: {len(rueck)} Gruppen schlechter als Bestwert"); return RC_RUECK
    if zonen: print(f"FOTOKANTEN ROT: {len(zonen)} Zonen passen nicht zu den Fotokanten: " + "; ".join(f"{z['name']} {z['median_cm']}" for z in zonen[:6])); return RC_ROT
    print("FOTOKANTEN GRUEN"); return RC_GRUEN


if __name__ == "__main__":
    sys.exit(main())
