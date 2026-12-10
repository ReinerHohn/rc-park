#!/usr/bin/env python3
"""erfindung_tor.py - TOR "ERFINDUNG OHNE FOTOBELEG": jede Geometrie, die ein Bau-Baustein aus einem ANNAHME-Rueckfall gebaut hat (ANNAHME-Register
audit/annahme_register.json, gestalt_quelle.annahme), muss von >= MIN_FOTOS Fotos BELEGT sein - sonst ROT (09.12.2026, TOR132 Nachbesserung).
Verwandt/Vorlaeufer: tools/aenderung_foto_tor.py (gepaarter Vergleich zweier STLs mit dem Finder-Lineal - hier wiederverwendet: mesh_laden, umgebung,
_finder_masken, masken_vergleich, QUOTE, STIMME_M; nichts dupliziert), tools/bestenliste_tor.py (gleiche Abstimmung gegen frueher abgenommene Staende),
tools/gestalt_quelle.py (Quelle als Feld je ELEMENT - sieht keine ANNAHME-Zweige INNERHALB eines foto-gemessenen Elements), tools/quellen_waechter.py.

WARUM (Nutzer 09.12. 23:18, Viewer kurz_20261209_213122: "an den Ecken steht jetzt Wand, es ist aber ein begehbarer Gang"; Koordinator: "beweise, dass die
Methode generalisiert ist, so etwas darf nicht nochmal passieren"):
  (1) TOR132 Stufe 3 (b9e11e58c) machte das Eckfeld des Umgangs zur MAUER, wenn eine Nachbarwand ihre Tiefe nicht misst - eine Mauer, die kein Foto zeigt.
      Der Beleg nannte sie "ANNAHME", das Element (Umgang) trug trotzdem eine gueltige gestalt_quelle (Zone/Pfosten aus Fotos) - Quellen-Pruefung gruen.
  (2) Bestenliste/Finder bewerten die ganze Modell-Foto-Abweichung: im dunklen Laufgang liefert das Foto kaum Kanten, ein offenes Eckfeld hat mehr
      Modellkanten (Rueckwand-Ecken, Deckenkante) ohne Fotokante als eine Mauer - SCHLIESSEN senkt die rote Kante (Bestenliste 852 -> 714 m). Klasse:
      "fehlende Fotokante = Gegenbeleg" - das Lineal belohnt WEGLASSEN/ZUMACHEN, wo das Foto dunkel ist; kein Tor fragte "ist das Gebaute BELEGT?".
LOESUNG (gepaart je Register-Eintrag, deterministisch): Modell wie gebaut (n) gegen GEGENVARIANTE (a) = gebaut MINUS Prismen (art 'voll': die ANNAHME hat dort
  Material hingestellt) bzw. PLUS Prismen (art 'leer': die ANNAHME hat dort eine Oeffnung). Je Foto mit derselben Kamera und dem Finder-Lineal; gezaehlt wird
  nur in den Prismen (+ BUENDEL_M): 'fuer' = Laenge, die NUR die Gegenvariante dem Foto widerspricht, 'gegen' = NUR die gebaute.
  Ein Foto stimmt, wenn |fuer - gegen| > STIMME_M. BELEGT nur bei >= MIN_FOTOS Fotos 'fuer' UND Anteil fuer/(fuer+gegen) >= QUOTE.
  Sonst ROT mit Grund: 'gegen' (Fotos sprechen fuer die Gegenvariante), 'unentschieden' (zu wenige Stimmen - Fotos sehen keinen Unterschied: ungesehen =
  unbelegt, ungesehene Wand nie erfinden), 'ungesehen' (< MIN_FOTOS Kameras sehen das Prisma). Eintraege ohne Ort (art 'text', aus Beleg-Texten:
  gestalt_quelle.annahmen_aus_belegen) = 'nicht pruefbar (kein Ort)' - gezaehlt und gelistet, nie 'belegt'.
  Gestalt kommt nie aus diesem Tor (GESTALT NUR AUS FOTOKANTEN: es urteilt nur, ob die Fotos eine ANNAHME-Geometrie belegen).
Aufruf:
  tools/py seg tools/erfindung_tor.py pruefen modelle/<obj>/objekt.json --stl X.stl --register audit/annahme_register.json --aus DIR
        [--elemente elemente.json] [--max_kam 16] [--nur TEXT] [--wolke aus]
rc 0 = alles belegt (oder nichts im Register), 5 = ROT (Zeilen 'ERFINDUNG OHNE FOTOBELEG ...'), 2 = kein Urteil (keine Kameras/STL/Register fehlt).
Ausgabe: DIR/erfindung_tor.json, DIR/bilder/eNN.jpg (FOTO | GEBAUT rote Kanten | GEGENVARIANTE). Test: tools/test_erfindung_tor.py (Urteil auf echten
Messwerten von kurz_20261209_213122, tools/testdaten/tor132_erfindung_messung.json)."""
import os, sys, json, time, argparse
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

MIN_FOTOS = 3          # A Nutzerregel: Beleg aus >= 3 Fotos (wie abweichungsfinder.MIN_FOTOS)
QUOTE = 2.0 / 3.0      # B wie aenderung_foto_tor.QUOTE (Zweidrittelmehrheit der abstimmenden Fotos)
STIMME_M = 0.2         # B wie aenderung_foto_tor.STIMME_M = Finder-TOL_M (Laengendifferenz je Foto, darunter Kantenrauschen)
MAX_KAM = 16           # B Laufzeit (~5 s je Render): die MAX_KAM Kameras mit dem groessten Prisma im Bild; >= 5 x MIN_FOTOS Stimmen moeglich
LINEAL = "positiv"    # 10.12.2026: Stimmen nur aus POSITIVEN Fotobelegen (aenderung_foto_tor.POSITIV_ARTEN); "voll" = alle Finder-Arten (alt, Schatten-Fehler: Kontrolle Tordurchfahrt)
RAND_M = 0.4           # B Zaehlraum = Prisma + 1 Voxel (BUENDEL_M 0,4 des Finders): Kanten AN der Prismenflaeche gehoeren zur Entscheidung


def dicke(kaesten):
    """Kleinste Ausdehnung der Prismen (Breite des Umrisses ueber alle Kantenrichtungen bzw. Hoehe) in m - 10.12.2026: Raum duenner als die Kantentoleranz
    des Finder-Lineals (abweichungsfinder.TOL_M) verschiebt keine Kante messbar; das Tor kann ihn nicht pruefen (nicht pruefbar, nie belegt)."""
    d = np.inf
    for k in kaesten or []:
        Q = np.asarray(k["xy"], float); d = min(d, float(k["z"][1]) - float(k["z"][0]))
        for a, b in zip(Q, np.roll(Q, -1, 0)):
            t = b - a; L = np.linalg.norm(t)
            if L < 1e-9: continue
            nn = np.array([-t[1], t[0]]) / L; d = min(d, float(np.ptp((Q - a) @ nn)))
    return d


def urteil(fotos, n_gesehen=None):
    """Reine Abstimmung (ohne GPU). fotos: Liste dict(nr, fuer_m, gegen_m) je Foto, das das Prisma sieht und gerendert wurde.
    -> dict(urteil 'belegt'|'rot', grund, n_fuer, n_gegen, n_stimmen, n_gesehen, anteil)."""
    fu = [f for f in fotos if f["fuer_m"] - f["gegen_m"] > STIMME_M]; ge = [f for f in fotos if f["gegen_m"] - f["fuer_m"] > STIMME_M]
    n_ges = len(fotos) if n_gesehen is None else int(n_gesehen); st = len(fu) + len(ge); q = len(fu) / st if st else 0.0
    e = dict(n_fuer=len(fu), n_gegen=len(ge), n_stimmen=st, n_gesehen=n_ges, anteil=round(q, 3),
             fotos_fuer=[f["nr"] for f in fu][:20], fotos_gegen=[f["nr"] for f in ge][:20])
    if n_ges < MIN_FOTOS: return dict(e, urteil="rot", grund=f"ungesehen: nur {n_ges} Fotos sehen den Raum (< {MIN_FOTOS}) - kein Fotobeleg")
    if len(fu) >= MIN_FOTOS and q >= QUOTE: return dict(e, urteil="belegt", grund=f"{len(fu)} Fotos belegen die gebaute Variante ({q:.0%} der Stimmen)")
    if len(ge) >= MIN_FOTOS and len(ge) > len(fu): return dict(e, urteil="rot", grund=f"gegen: {len(ge)} Fotos sprechen fuer die Gegenvariante, {len(fu)} dafuer")
    return dict(e, urteil="rot", grund=f"unentschieden: {len(fu)} Fotos dafuer, {len(ge)} dagegen von {n_ges} sehenden (Beleg braucht >= {MIN_FOTOS} und {QUOTE:.0%})")


def register_laden(pfad, elemente=None):
    """Register-Eintraege (alle Schritte) + Eintraege aus Beleg-Texten (elemente.json 'belege', ohne Ort). -> Liste."""
    out = []
    if pfad and os.path.exists(pfad):
        for s, L in (json.load(open(pfad)).get("schritte") or {}).items(): out += [dict(e, schritt=e.get("schritt") or s) for e in L]
    if elemente and os.path.exists(elemente):
        import gestalt_quelle as GQ
        J = json.load(open(elemente)); B = J.get("belege") if isinstance(J, dict) else J
        bek = {(e.get("element"), e.get("zweig")) for e in out}
        out += [e for e in GQ.annahmen_aus_belegen(B if isinstance(B, list) else []) if (e["element"], e["zweig"]) not in bek]
    return out


def _innen(P, poly, r=0.0):
    """Punkte P (N, 2) im Polygon oder naeher als r an seinem Rand."""
    P = np.asarray(P, float); Q = np.asarray(poly, float); c = np.zeros(len(P), bool); dmin = np.full(len(P), np.inf)
    for a, b in zip(Q, np.roll(Q, -1, 0)):
        k = (a[1] > P[:, 1]) != (b[1] > P[:, 1])
        with np.errstate(divide="ignore", invalid="ignore"):
            x = a[0] + (P[:, 1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
        c ^= k & (P[:, 0] < x)
        ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1); dmin = np.minimum(dmin, np.linalg.norm(P - (a + t[:, None] * ab), axis=1))
    return c | (dmin <= r)


def im_raum(P3, kaesten, r=RAND_M):
    m = np.zeros(len(P3), bool)
    for k in kaesten:
        z0, z1 = k["z"]; m |= _innen(P3[:, :2], k["xy"], r) & (P3[:, 2] >= z0 - r) & (P3[:, 2] <= z1 + r)
    return m


def art_bestimmen(mesh, kaesten, n=6):
    """art 'auto' (10.12.2026, Messstufe umgang_eckbeleg: dasselbe Prisma kann im Vorlauf-STL gefuellt oder offen sein): Anteil der Gitterpunkte im
    Prisma, die im gebauten Modell liegen. > 1/2 -> 'voll' (Gegenvariante nimmt weg), sonst 'leer' (Gegenvariante fuellt). -> (art, anteil)."""
    P = []
    for k in kaesten:
        xy = np.asarray(k["xy"], float); lo, hi = xy.min(0), xy.max(0); z0, z1 = map(float, k["z"])
        g = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], n + 2)[1:-1], np.linspace(lo[1], hi[1], n + 2)[1:-1], np.linspace(z0, z1, n + 2)[1:-1]), -1).reshape(-1, 3)
        P.append(g[_innen(g[:, :2], xy)])
    P = np.concatenate(P) if P else np.zeros((0, 3))
    if not len(P): return "leer", 0.0
    a = float(np.mean(mesh.contains(P)))
    return ("voll" if a > 0.5 else "leer"), round(a, 3)


def variante(mesh, kaesten, art):
    """Gegenvariante: gebaut MINUS Prismen (art voll) bzw. PLUS Prismen (art leer), Boolesch mit manifold3d. -> trimesh."""
    import trimesh
    from manifold3d import Manifold, Mesh, CrossSection
    m = mesh.copy(); m.merge_vertices()                                         # STL-Dreiecke einzeln -> erst Kanten teilen, sonst NotManifold
    M = Manifold(Mesh(vert_properties=np.asarray(m.vertices, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
    if str(M.status()).split(".")[-1] != "NoError" or M.volume() <= 0: raise ValueError(f"Modell nicht geschlossen ({M.status()})")
    for k in kaesten:
        xy = np.asarray(k["xy"], float)
        a2 = 0.5 * np.sum(xy[:, 0] * np.roll(xy[:, 1], -1) - np.roll(xy[:, 0], -1) * xy[:, 1])
        if a2 < 0: xy = xy[::-1]
        z0, z1 = map(float, k["z"]); P = Manifold.extrude(CrossSection([xy.tolist()]), z1 - z0).translate((0, 0, z0))
        M = (M - P) if art == "voll" else (M + P)
    G = M.to_mesh(); return trimesh.Trimesh(np.asarray(G.vert_properties)[:, :3], np.asarray(G.tri_verts), process=False)


def _sichtbar(cam, kaesten, rv):
    """Grobe Vorwahl ohne Render: Prismen-Mitte vor der Kamera und im Bild -> projizierte Groesse (px) oder 0."""
    k = cam["k"]; R = np.asarray(cam["R"], float); t = np.array(k["t"], float).ravel(); W, H = float(k["bild"][0]), float(k["bild"][1])   # wie abweichungsfinder.rendern/foto_arbeit
    f = float(k["f_px"]); E = np.array([[x, y, z] for kk in kaesten for (x, y) in kk["xy"] for z in kk["z"]], float) + rv
    X = E @ R.T + t
    if (X[:, 2] <= 0.5).any(): return 0.0
    u = f * X[:, 0] / X[:, 2] + float(k.get("cx", W / 2)); v = f * X[:, 1] / X[:, 2] + float(k.get("cy", H / 2))
    if u.mean() < 0 or v.mean() < 0 or u.mean() > W or v.mean() > H: return 0.0
    return float(np.ptp(u) * np.ptp(v))


FREI_MIN = 0.3         # B Anteil der Raum-Proben (im Bild), die der Strahl von der Kamera frei erreicht - darunter sieht das Foto den Raum nicht (Ueberstand, Laibung)
FREI_TOL_M = 0.35      # B erster Modelltreffer bis so weit VOR der Probe zaehlt noch als frei (Eckpfeiler-Frontschicht UMGANG_PFEILER_W 0,3 m + Rand)


def _proben(kaesten, n=4):
    """Proben auf dem Rand der Prismen: je Umrisskante n Punkte x 3 Hoehen (5 cm innerhalb von z0/z1)."""
    P = []
    for k in kaesten:
        xy = np.asarray(k["xy"], float); z0, z1 = map(float, k["z"]); zz = np.linspace(z0 + 0.05, z1 - 0.05, 3) if z1 - z0 > 0.1 else [0.5 * (z0 + z1)]
        for a, b in zip(xy, np.roll(xy, -1, 0)):
            for s in np.linspace(0, 1, n, endpoint=False): P += [[*(a + s * (b - a)), z] for z in zz]
    return np.asarray(P, float).reshape(-1, 3)


def kameras_fuer_raum(kams, kaesten, rv, NB, max_kam):
    """KAMERAWAHL MIT SICHT (10.12.2026, Planschritt M1): die max_kam Kameras mit der groessten Projektion des Raums UNTER DENEN, die ihn frei sehen
    (Strahl Kamera -> Probe trifft das gebaute Modell NB = (Intersector, Mesh im Kamerarahmen) erst an der Probe, FREI_TOL_M; >= FREI_MIN der Proben im Bild).
    Grund: Wahl nur nach Projektion (_sichtbar) nahm an den Umgang-Ecken 9-14 von 16 steile Nahblicke, in denen der Dachueberstand die Ecke verdeckt; 164-273
    Kameras sahen sie frei. -> (Liste nr, Zaehler dict(im_bild, frei, verdeckt))."""
    P = _proben(kaesten) + rv; ray = NB[0]; kand = []; Z = dict(im_bild=0, frei=0, verdeckt=0)
    for c in kams:
        sz = _sichtbar(c, kaesten, rv)
        if sz <= 0: continue
        k = c["k"]; R = np.asarray(c["R"], float); t = np.array(k["t"], float).ravel(); W, H = float(k["bild"][0]), float(k["bild"][1]); f = float(k["f_px"])
        X = P @ R.T + t; vor = X[:, 2] > 0.5
        u = f * X[:, 0] / np.maximum(X[:, 2], 1e-6) + float(k.get("cx", W / 2)); v = f * X[:, 1] / np.maximum(X[:, 2], 1e-6) + float(k.get("cy", H / 2))
        im = vor & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        if im.mean() < FREI_MIN: continue
        Z["im_bild"] += 1
        C = -R.T @ t; Q = P[im]; d = Q - C; L = np.linalg.norm(d, axis=1); d = d / L[:, None]
        loc, idx, _ = ray.intersects_location(np.repeat(C[None], len(Q), 0), d, multiple_hits=False)
        hit = np.full(len(Q), np.inf); hit[idx] = np.linalg.norm(loc - C, axis=1)
        if np.mean(hit >= L - FREI_TOL_M) >= FREI_MIN: Z["frei"] += 1; kand.append((sz, c["nr"]))
        else: Z["verdeckt"] += 1
    kand.sort(key=lambda x: (-x[0], x[1]))
    return [nr for _, nr in kand[:max_kam]], Z


def _bild(pfad, kacheln, kopf):
    import cv2
    if not kacheln: return None
    b = max(k.shape[1] for k in kacheln); kacheln = [np.pad(k, ((0, 0), (0, b - k.shape[1]), (0, 0)), constant_values=255) for k in kacheln]
    K = np.full((30, b, 3), 255, np.uint8); cv2.putText(K, kopf[:110], (5, 21), 0, 0.5, (0, 0, 0), 1)
    cv2.imwrite(pfad, np.vstack([K] + kacheln), [cv2.IMWRITE_JPEG_QUALITY, 85]); return pfad


def pruefen(a):
    import cv2
    import abweichungsfinder as AF, aenderung_foto_tor as AT, fotokanten_tor as FK_
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    t0 = time.time(); AF.KANTENTIEFE = False
    if not os.path.isfile(a.stl): print(f"KEIN URTEIL: STL {a.stl} fehlt"); return 2
    if not (a.register and os.path.exists(a.register)) and not a.elemente: print(f"KEIN URTEIL: Register {a.register} fehlt"); return 2
    REG = register_laden(a.register, a.elemente)
    if a.nur: REG = [e for e in REG if a.nur in (e.get("element", "") + " " + e.get("zweig", "") + " " + e.get("kennung", ""))]
    import abweichungsfinder as AF0
    mit = [e for e in REG if e.get("kaesten") and e.get("art") in ("voll", "leer", "auto")]; ohne = [e for e in REG if e not in mit]
    duenn = [e for e in mit if dicke(e["kaesten"]) < AF0.TOL_M]; mit = [e for e in mit if e not in duenn]
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
    erg = dict(werkzeug="tools/erfindung_tor.py", stl=os.path.abspath(a.stl), register=a.register, n_register=len(REG), n_mit_ort=len(mit), n_ohne_ort=len(ohne),
               konstanten=dict(LINEAL=LINEAL, MIN_FOTOS=MIN_FOTOS, QUOTE=round(QUOTE, 3), STIMME_M=STIMME_M, MAX_KAM=a.max_kam, RAND_M=RAND_M), eintraege=[], nicht_pruefbar=[
                   dict(kennung=e.get("kennung"), element=e.get("element"), zweig=e.get("zweig"), urteil="nicht pruefbar (Mass-ANNAHME ohne Gegenvariante)" if e.get("kaesten") else "nicht pruefbar (kein Ort)") for e in ohne]
                   + [dict(kennung=e.get("kennung"), element=e.get("element"), zweig=e.get("zweig"), urteil=f"nicht pruefbar (Raum {dicke(e['kaesten']):.3f} m duenner als "
                           f"Finder-Kantentoleranz {AF0.TOL_M} m)") for e in duenn], n_unter_aufloesung=len(duenn))
    if mit:
        objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); mN, off = AT.mesh_laden(a.stl, obj)
        U = AT.umgebung(objp, obj, mN, 0, None, None, None, a.wolke)
        if U is None: print("KEIN URTEIL: keine Kameras"); return 2
        rv = U["rv"]; mB = mN.copy(); mB.apply_translation(rv); NB = (RayMeshIntersector(mB), mB)
        varis = []
        for e in mit:
            kk = [dict(xy=(np.asarray(k["xy"], float) - off[:2]).tolist(), z=[float(k["z"][0]) - off[2], float(k["z"][1]) - off[2]]) for k in e["kaesten"]]
            if e.get("art") == "auto":
                e = dict(e); e["art"], e["anteil_gebaut"] = art_bestimmen(mN, kk)
            try: mA = variante(mN, kk, e["art"]); mA.apply_translation(rv); varis.append((e, kk, (RayMeshIntersector(mA), mA), None))
            except Exception as x_: varis.append((e, kk, None, f"kein Urteil - Gegenvariante nicht baubar: {type(x_).__name__}: {str(x_)[:120]}"))
        wahl = {}; sicht = {}
        # S04 10.12.: Kandidaten = ALLE zugelassenen Kameras (SfM gut + kanten_gut), nicht der Kasten-Satz des Finders (ganzes Modell >= 60 % im Bild und
        # >= MIN_BILDANTEIL: Nahaufnahmen eines Raums fielen raus) - Ortsprobe nach Sicht auf den Ort (abweichungsfinder.ort_zugelassen)
        pool, pz = AF.ort_zugelassen(objp, obj, os.path.dirname(os.path.dirname(os.path.dirname(objp))), rv); n_finder = len(U["kams"])
        pool = pool or U["kams"]; erg["kameras_zugelassen"] = dict(pz, finder_kastensatz=n_finder)
        print(f"  Kameras fuer Ortsproben: {pz} (Finder-Kastensatz {n_finder})", flush=True)
        for i, (e, kk, A, g) in enumerate(varis):
            wahl[i], sicht[i] = kameras_fuer_raum(pool, kk, rv, NB, a.max_kam)                # M1 10.12.: nur Kameras, die den Raum frei sehen
            fk_ = {c["nr"] for c in U["kams"]}; sicht[i]["davon_finder_kastensatz"] = sum(1 for nr in wahl[i] if nr in fk_)
            print(f"  Kamerawahl {e.get('kennung') or e.get('element')}: {sicht[i]['im_bild']} im Bild, {sicht[i]['frei']} frei, {sicht[i]['verdeckt']} verdeckt "
                  f"-> {len(wahl[i])} gewaehlt (von {len(pool)} zugelassenen; {sicht[i]['davon_finder_kastensatz']} davon im Finder-Kastensatz)", flush=True)
        alle = sorted({nr for v in wahl.values() for nr in v}); fotos = {i: [] for i in wahl}; kach = {i: [] for i in wahl}; gesehen = {i: 0 for i in wahl}
        print(f"erfindung_tor: {len(mit)} Eintraege mit Ort, {len(ohne)} ohne Ort, {len(alle)} Kameras", flush=True)
        if U["seg_dir"]: U["segnamen"] = AF.seg_rechnen([c for c in pool if c["nr"] in alle], U["seg_dir"], AF.BREITE) or U["segnamen"]   # Stoerer auch fuer neue Kameras
        erg["ohne_himmelsmaske"] = sorted(nr for nr in alle if isinstance(FK_.himmel_laden(U["hdirs"], nr, 4, 4), str))
        if erg["ohne_himmelsmaske"]: print(f"  WARNUNG: {len(erg['ohne_himmelsmaske'])} gewaehlte Kameras ohne Himmelsmaske (Himmel zaehlt als Flaeche)", flush=True)
        for cam in pool:
            if cam["nr"] not in alle: continue
            n, gr = AT._finder_masken(cam, NB[0], NB[1], U["hdirs"], U["seg_dir"], U["segnamen"], AF.BREITE)
            if n is None: continue
            P0 = n["P0"]; im = None
            if LINEAL == "positiv": n = dict(n, bad=n["bad_positiv"])
            for i, (e, kk, A, g) in enumerate(varis):
                if A is None or cam["nr"] not in wahl[i]: continue
                al, gr = AT._finder_masken(cam, A[0], A[1], U["hdirs"], U["seg_dir"], U["segnamen"], AF.BREITE,
                                           kam_px_fest=AT.lineal_der_referenz(n))          # S2 10.12.: Gegenvariante mit dem Lineal des gebauten Stands
                if al is None: continue
                if LINEAL == "positiv": al = dict(al, bad=al["bad_positiv"])
                r, _ = AT.masken_vergleich(cam["nr"], al, n, rv, mit_bild=False)
                diff_px = r["aender_px"]
                if diff_px < AT.MIN_AENDER_PX: continue                      # Kamera sieht keinen Unterschied (verdeckt/zu klein) -> sieht den Raum nicht
                gesehen[i] += 1
                vx = r.get("voxel") or {}
                if vx:
                    K = np.array(list(vx.keys()), float); V = np.array(list(vx.values()), float); P3 = (K + 0.5) * AT.BUENDEL_M
                    m = im_raum(P3, kk); ge_, fu_ = float(V[m, 0].sum()), float(V[m, 1].sum())
                else: ge_ = fu_ = 0.0
                fotos[i].append(dict(nr=cam["nr"], fuer_m=round(fu_, 3), gegen_m=round(ge_, 3), aender_px=diff_px))
                if len(kach[i]) < 4:
                    if im is None: im = cv2.imdecode(n["im"], cv2.IMREAD_COLOR)
                    E3 = np.array([[x, y, z] for k in kk for (x, y) in k["xy"] for z in k["z"]], float)
                    reg = dict(kasten=[(E3.min(0) - 1.0).tolist(), (E3.max(0) + 1.0).tolist()]); ab = AT._ausschnitt(reg, dict(rv=rv, R=n["R"], t=n["t"], P0=P0), rand=0.0)
                    if ab:
                        x0, y0, x1, y1 = ab; c = im[y0:y1, x0:x1]; nb = c.copy(); nb[n["me"][y0:y1, x0:x1]] = (0, 0, 255); ab_ = c.copy(); ab_[al["me"][y0:y1, x0:x1]] = (255, 120, 0)
                        z = np.hstack([c, nb, ab_]); s_ = 220.0 / z.shape[0]; z = cv2.resize(z, (max(1, int(z.shape[1] * s_)), 220))
                        cv2.putText(z, f"{cam['nr'][:28]} fuer {fu_:.1f} / gegen {ge_:.1f} m  FOTO|GEBAUT|GEGEN", (4, 14), 0, 0.4, (255, 255, 255), 1); kach[i].append(z)
            print(f"  {cam['nr']}: {sum(1 for i in wahl if cam['nr'] in wahl[i])} Eintraege", flush=True)
        for i, (e, kk, A, g) in enumerate(varis):
            u = dict(urteil="rot", grund=g) if g else urteil(fotos[i], gesehen[i])
            bild = _bild(os.path.join(a.aus, "bilder", f"e{i + 1:02d}.jpg"), kach[i], f"{u['urteil'].upper()} {e.get('element')} ({e.get('art')}): {u['grund']}")
            erg["eintraege"].append(dict(kennung=e.get("kennung"), element=e.get("element"), zweig=e.get("zweig"), art=e.get("art"), kaesten=e.get("kaesten"),
                                         schritt=e.get("schritt"), fotos=fotos[i], bild=bild, kamerawahl=dict(sicht[i], gewaehlt=wahl[i]),**({"anteil_gebaut": e["anteil_gebaut"]} if "anteil_gebaut" in e else {}), **u))
    rot = [e for e in erg["eintraege"] if e["urteil"] == "rot"]; erg["rot"] = [dict(kennung=e["kennung"], element=e["element"], text=f"ERFINDUNG OHNE FOTOBELEG {e['element']}: "
                                                                                    f"{e['zweig']} - {e['grund']}" + (f" -> {e['bild']}" if e.get("bild") else "")) for e in rot]
    erg["laufzeit_s"] = round(time.time() - t0, 1)
    json.dump(erg, open(os.path.join(a.aus, "erfindung_tor.json"), "w"), indent=1, ensure_ascii=False)
    for e in erg["eintraege"]: print(f"{'ERFINDUNG OHNE FOTOBELEG' if e['urteil'] == 'rot' else 'BELEGT'} {e['element']} ({e['art']}): {e['grund']}" + (f" -> {e['bild']}" if e.get("bild") else ""), flush=True)
    print(f"ERGEBNIS erfindung_tor: {len(rot)} ROT, {len(erg['eintraege']) - len(rot)} belegt, {len(ohne)} nicht pruefbar (kein Ort / Mass-ANNAHME), {len(duenn)} unter Aufloesung von {len(REG)} Register-Eintraegen "
          f"({erg['laufzeit_s']:.0f} s) -> {os.path.join(a.aus, 'erfindung_tor.json')}", flush=True)
    return 5 if rot else 0


def main(argv=None):
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("pruefen"); p.add_argument("objekt"); p.add_argument("--stl", required=True); p.add_argument("--register"); p.add_argument("--elemente")
    p.add_argument("--aus", required=True); p.add_argument("--max_kam", type=int, default=MAX_KAM); p.add_argument("--nur"); p.add_argument("--wolke", default=None)
    a = ap.parse_args(argv)
    return pruefen(a)


if __name__ == "__main__":
    sys.exit(main())
