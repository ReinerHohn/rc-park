#!/usr/bin/env python3
"""luecken_aus_kanten.py - KETTENSTUFE 'bauplan_luecken' (08.12.2026, Zweig bruecke-stufe-1208): fehlende Teile aus UNERKLAERTEN Fotokanten.
Verwandt: tools/verbindung_kanten.py (Erkennung Anker->Anker je Kiste), tools/sehstrahl_freiraum.py (Freiraum-UND-Tor), tools/abweichungsfinder.py (Flecken = Eingang), tools/hoehen_angleich.py (gleicher Eingang sweep.npz), tools/ebenen_schleife.py (Arbeitsliste).
OBERSTE REGEL: Gestalt nur aus Fotokanten - Eingang sind triangulierte Fotokanten, die das Modell nicht erklaert; der Koerper kommt aus der Annahme von
Strecken Anker -> Anker (tools/verbindung_kanten.erkennen, beliebige Modellflaechen) und bauteile.verbindung_aus_kanten. Das Modell liefert nur Anker,
Verdecker und den Abstand 'erklaert/unerklaert'. Keine Objektnamen, keine festen Koordinaten; Bruecke/First/Wange/Platte sind nur AUSGABE-Klassen.

Ablauf:
 (1) EINGANG (kandidaten): (a) triangulierte Kantenpunkte der Kantenstufe (<daten>/kanten/sweep.npz: P, s, ref) - unerklaert, wenn weiter als
     tol = max(2 x LUFT_M, 3 x Median-Abstand aller Kantenpunkte) von der Modelloberflaeche (Rauschmass aus den Daten selbst); Buendel = raeumliche
     Komponenten (Radius KOMP_R), Mehrfoto (>= KOMP_REFS Referenzfotos), Kiste = Komponente + naechste Modellflaechen (Anker). Komponente ohne
     Modellflaeche in ANBINDEN_M = 'unerklaert_ohne_anker' (Fremdobjekt oder freistehendes Teil) -> Befund, nicht gebaut.
     (b) Finder-Befunde (abweichungen_liste.json/abweichungen.json, art fehlt_kante/versetzt/fehlt_umriss/umriss_innen) -> Kiste um den Fleck.
     (c) 08.12. Befund-Register (tools/befunde_status.json, offen/in_arbeit, Feld 'ort' aus Finder-Fleck/Foto-Triangulation; --register/--befund)
     -> Kiste um den Ort, IMMER zuerst (eine benannte Arbeitsstelle darf nicht hinter der Kistengrenze verschwinden; befund_id im Ergebnis).
     Reihenfolge danach: Flecken MIT unerklaerten Kantenpunkten (zwei unabhaengige Quellen, Schwere), dann Komponenten (Punkte x Fotos), dann Flecken allein.
     Hoechstens MAX_KISTEN (RCPARK_LUECKEN_KISTEN); der Rest steht als 'nicht_geprueft' im JSON (nie still).
 (2) NULLKONTROLLE (null_kisten, allgemeine Regel): >= N_NULL Stellen, deren Kantenpunkte alle ERKLAERT sind (oder ohne Kantenstufe: Modellflaeche),
     >= NULL_ABSTAND_M von jedem Kandidaten, von moeglichst vielen Kameras gesehen, untereinander auseinander -> volle Erkennung; jede angenommene
     Kante dort = Schein-Kandidat. Schein > 0 oder < N_NULL auswertbare Stellen -> NICHTS bauen.
 (3) KAMERAS: ALLE registrierten (verbindung_kanten.kameras_laden alle=True), Zeile 'KAMERAS geladen x von y'; Foto fehlt -> eingabe_zaehlung.
 (4) DREI STICHPROBEN je Kiste (Quote haengt von der Stichprobe ab, kamera-zeugen-1208): 'alle' (jede sichtbare Ansicht), 'standard' (je Quelle
     <= QUELLE_MAX, nach Azimut auf MAX_ANSICHTEN ausgeduennt = Suche), 'je_quelle' (je Quelle <= QUELLE_MAX). Je Kandidat in JEDER Stichprobe:
     Quote je Kante, Gruppen sehend/stuetzend, Rueckprojektions-F1 ohne/mit, Fotos besser.
 (5) BAU nur, wenn in ALLEN drei Stichproben jede Kante Quote >= QUOTE_STICHPROBE UND das Tor besteht (F1 im Mittel besser UND Mehrheit der Fotos mit
     Bildaenderung besser) UND die Nullkontrolle 0 Schein-Kandidaten hat UND (08.12.) der Freiraum aus Sehstrahlen frei ist (sehstrahl_freiraum.und_tor,
     'schein' sperrt, 'ungesehen' nur Vermerk - Verbindung liegt an einer Flaeche; RCPARK_LUECKEN_FREIRAUM=0 schaltet ab, vermerkt). Sonst Befund 'luecke_unsicher' mit Fotoauftrag (Standpunkt ausserhalb
     des Modells, Zielflaeche von vorn - verbindung_kanten.fotoauftrag).
GRENZEN (als Befund gemeldet): eine einzelne Linie ohne zweite verbundene Kante (keine Flaeche bestimmt), nicht-konvexe/gekruemmte Teile (die Huelle
passt nicht -> Tor rot), Flaechen ohne Kantenkontrast, Teile ohne Anker am Modell.
Ausgabe: <audit>/luecken_aus_kanten.json (gebaut: Huellpunkte im Generatorrahmen -> bauteile.luecken_aus_json; befunde; nullkontrolle; kandidaten;
kameras). Bilder (--bilder DIR): >= 6 Fotos aus >= 3 Sehgruppen je Kandidat mit Kanten, rot = Modell (mit Teil, wenn gebaut), gruen = gefundene Kanten.
rc 0 = mindestens ein Teil gebaut (Neubau), 2 = nichts gebaut (Befunde im JSON), 3 = nichts pruefbar (keine Kandidaten/keine Kamera).
Misst auf dem Modell OHNE fruehere Teile (gesamtkette baut vorher mit OHNE_LUECKEN=1).
Aufruf: tools/py tools/luecken_aus_kanten.py <objekt.json> [--stl S] [--kanten sweep.npz] [--abweichungen A] [--aus <audit>] [--bilder DIR] [--max_kisten 4]
Test: tools/test_luecken_aus_kanten.py. Doku: Doku/projekt/kanten-messen/verbindung.md.
"""
import os, sys, json, math, time, glob, hashlib, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import verbindung_kanten as VK

KOMP_R = 0.35             # Kantenpunkte naeher als so viel gehoeren zu einem Buendel (~2 x Ankerraster)
KOMP_MIN = 12             # Buendel mit weniger Punkten = Rauschen
KOMP_REFS = 3             # ... und aus mindestens so vielen Referenzfotos (Mehrfoto, wie FOTOS_MIN)
KOMP_VEREIN_M = 1.0       # Buendel, deren Kisten sich bis auf so viel naehern, gehoeren zu einem Kandidaten
KISTE_MIN_M = 2.5         # Kandidaten-Kiste mindestens so gross je Achse (Anker auf den Flaechen ringsum; Fleck-Kisten sind 3 m + Rand)
ANBINDEN_M = 1.0          # Buendel braucht Modellflaeche so nah (Anker), sonst 'unerklaert_ohne_anker'
KISTE_MAX_M = 6.0         # groessere Buendel werden in Zellen geteilt
ZELLE_M = 3.0
FLECK_RAND = 1.5          # Kiste um einen Finder-Fleck (wie kamera_zeugen_1208 / verbindung_modellpx_1208)
FLECK_NAEHE_M = 1.5       # Fleck 'mit Kantenpunkten', wenn unerklaerte Punkte so nah liegen
MAX_KISTEN = int(os.environ.get("RCPARK_LUECKEN_KISTEN", "2"))   # Laufzeit: je Kiste 3-17 min mit allen Kameras (Probelauf 08.12.: 5 Kisten 41 min)
# 08.12.2026 Probelauf Schwabentor: K3 bestand ALLE Tore (Quote 0,71-0,78, F1 besser 40/53, Flaechenrand 43/47, Nullkontrolle 0) - im Bild ist es der
# Fahrdraht-Ausleger an der Nordwand (Fremdobjekt mit echten Kanten). Darum baut die Stufe nur mit RCPARK_LUECKEN_BAUEN=1; sonst 'baubar' + Befund
# 'luecke_baubar' (Bild ansehen), bis ein Fremdobjekt-Test (Ausleger/Lampe/Draht vor der Wand) existiert.
BAUEN = os.environ.get("RCPARK_LUECKEN_BAUEN", "0") == "1"
N_NULL = int(os.environ.get("RCPARK_LUECKEN_NULL", "2"))   # Nullkontrolle: so viele Stellen je Lauf (Auftrag 08.12.: mindestens 2; Beweislauf 09.12.: 8)
# 09.12.2026 MESSGROESSE DER NULLKONTROLLE (Koordinator: Verbesserung der Messgroesse, keine Lockerung): gezaehlt werden FALSCH GEBAUTE KOERPER der ganzen
# Stufe (Linie -> Koerper -> drei Stichproben -> Rueckprojektions-Tor -> Freiraum, gleiche Kiste-waechst-Regel wie die Kandidaten), nicht jede Linie der
# Erstsuche. Anlass: Treppendach bestand alle Tore, gesperrt nur von 3 Erstsuch-Linien auf Quaderfugen (N1 Suedwand z 8,8), die nie einen Koerper ergaeben.
# Die alte Zaehlung bleibt als Zusatzausgabe (schein_linien, WARNUNG).
# STAND 09.12.: Bedingung (1) NICHT erfuellt - Synthetik baut mit der neuen Messgroesse 2 Schein-Koerper auf gemalter Quaderwand (N1, N5: Freiraum
# 'ungesehen' = 1 Kameragruppe, alle Tore gruen); darum bleibt die ALTE Zaehlung Standard, neue nur mit RCPARK_LUECKEN_NULL_KOERPER=1 (Diagnose).
# Roter Abnahmetest: tools/test_luecken_nullkontrolle.py (bewusst NICHT im Schnelltest, bis N1/N5 ohne Lockerung abgefangen werden).
NULL_GANZE_STUFE = os.environ.get("RCPARK_LUECKEN_NULL_KOERPER", "0") == "1"
NULL_ABSTAND_M = 4.0
NULL_RAND_M = 0.5        # Nullstelle: kein unerklaerter Kantenpunkt in Kiste + so viel Rand
NULL_PROBEN = 120         # so viele Kandidaten-Stellen werden auf Kamerasicht gezaehlt
QUOTE_STICHPROBE = 0.45   # Quote je Kante in JEDER Stichprobe (Auftrag 08.12.)
BILDER_MIN, BILDER_GRUPPEN_MIN = 6, 3
STICHPROBEN = ("alle", "standard", "je_quelle")
FRAGT = ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")
# 08.12.2026 (Zweig verbindung-stufe-1208): Freiraum aus Sehstrahlen (tools/sehstrahl_freiraum.und_tor) als UND-Tor nach dem Rueckprojektions-Tor -
# Rueckprojektion allein liess einen Schein-Koerper aus Texturlinien bestehen (flaechen-orakel N3). 'schein' sperrt immer.
FREIRAUM = os.environ.get("RCPARK_LUECKEN_FREIRAUM", "1") == "1"
# 'ungesehen' (zu wenige Sehstrahlen HINTER dem Teil) sperrt hier NICHT: eine Verbindung liegt per Definition an einer Wand/einem Dach - dahinter sieht keine
# Kamera etwas (test_luecken_aus_kanten L1e: echtes Anschlussdach = ungesehen, 1 Zeuge, 39 Strahlen). Vermerk im Ergebnis + Hinweis, Bild pruefen.
FREIRAUM_UNGESEHEN_SPERRT = os.environ.get("RCPARK_LUECKEN_FREIRAUM_UNGESEHEN_SPERRT", "0") == "1"
# 08.12.2026: Eingang auch aus dem Befund-Register (tools/befunde_status.json, Feld 'ort' = Fleck eines Finder-Laufs oder Foto-Triangulation,
# tools/finder_recall.py) - ein offener Befund mit Ort ist eine Arbeitsstelle, auch wenn der aktuelle Finder-Lauf dort nichts meldet.
REGISTER_STATUS = ("offen", "in_arbeit")
WACHS_RAND_M = 0.35       # Kanten-Endpunkt so nah an einer Kistenseite = Teil laeuft hinaus -> Kiste waechst (= KOMP_R, Buendelradius)
WACHS_RUNDEN = 2          # hoechstens so oft wachsen (Laufzeit: je Runde eine volle Pruefung)
# 12.12.2026 FLECK -> GESTALT (Zweig fleck-gestalt-1212, KET184/MM35, Auftrag .claude/auftraege/FLECK_ZU_GESTALT_1212.md): das Wort 'Formauftrag' im
# Finder bekommt einen Abnehmer. (a) AUSWAHL (fleck_auswahl): Finder-Flecken der Arten FRAGT, Klasse 'modell' (Foto-Segmentierung: Gebaeude, kein
# Fremdobjekt), Schwere ueber dem Rauschband der Gesamtsumme (tools/abweichung_rauschen.json band.summe_schwere: ein Fleck, der allein groesser ist als
# die Schwankung der GANZEN Summe zwischen Wiederholungen, ist kein Rauschen), und NICHT einem einzigen sicher zugeordneten Bauteil gehoerig (das hat
# seine eigene Stufe/bauteil-runde). Beschriftung 'Verbindung fehlt zwischen <A> und <B>', wenn der Fleck-Kasten zwei Koerper beruehrt.
# (b) BAU: Kandidaten aus AUSGEWAEHLTEN Finder-Flecken duerfen bauen (RCPARK_LUECKEN_FLECK_BAUEN, Standard 1) - der Fleck ist der Beleg, dass das
# Foto dort Gebaeude zeigt (Fahrdraht-Ausleger 08.12. kam aus Kantenpunkten ohne Fleck). Reine Kanten-Kandidaten bleiben 'baubar' (RCPARK_LUECKEN_BAUEN).
# (c) TOR GEPAART (gepaart_tor, Unterbefehl 'gepaart'): nach dem Bau Finder auf dem STL OHNE und MIT Teil (gleicher Fotosatz); Teil bleibt nur, wenn
# die Fleck-Schwere im Kasten sinkt und kein neuer Fleck ueber dem Band entsteht - sonst 'gesperrt' + 'FORMAUFTRAG OFFEN: <Grund>' + Fotoauftrag.
AUSWAHL_ARTEN = ("fehlt_kante",)   # Auftrag: fehlende Kante = fehlende Gestalt; versetzt/Umriss gehoeren den Bauteil-/Umriss-Stufen
# 13.12.2026 Abnahme Hauptsitzung: Standard war AUS, solange tools/test_luecken_nullkontrolle.py ROT war; seit textur_probe (verbindung_kanten) Q1-Q4 gruen und im Schnelltest -> AN
FLECK_BAUEN = os.environ.get("RCPARK_LUECKEN_FLECK_BAUEN", "1") == "1"
KOERPER_RAND_M = 0.3      # Koerper beruehrt den Fleck-Kasten, wenn seine Oberflaeche so nah am Kasten liegt (= Anbinde-Weite verbindung_kanten ANBINDEN_M)
KOERPER_MIN_M = 1.0       # Zusammenhangskomponente zaehlt als KOERPER ab dieser Kisten-Diagonale (kleiner = Zierteil/Splitter, kein Anschlusspartner)
GEPAART_RAND_M = 1.5      # gepaartes Tor: Flecken im Teil-Kasten + so viel Rand gehoeren zum Teil (= FLECK_RAND, Kiste um den Fleck)
GEPAART_GLEICH_M = 0.8    # neuer Fleck = kein Fleck gleicher Art im alten Lauf naeher als so viel (= abweichung_bilanz BUENDEL_M)


# ---------------------------------------------------------------- (1) Eingang: unerklaerte Fotokanten + Finder-Flecken
def oberflaeche_baum(mesh, dicht=0.05, n_max=600000, seed=0):
    import trimesh
    from scipy.spatial import cKDTree
    n = int(min(n_max, max(20000, mesh.area / dicht ** 2))); S, _ = trimesh.sample.sample_surface(mesh, n, seed=seed)
    return cKDTree(S), S


def unerklaert(mesh, P, baum=None):
    """-> (d je Kantenpunkt, tol, maske unerklaert). tol aus den Daten: 3 x Median-Abstand (Rauschen der Triangulation), mindestens 2 x LUFT_M."""
    baum = baum or oberflaeche_baum(mesh)[0]; d, _ = baum.query(P)
    tol = float(max(2 * VK.LUFT_M, 3 * np.median(d))) if len(d) else 2 * VK.LUFT_M
    return d, tol, d > tol


def _komponenten(X, r):
    from scipy.spatial import cKDTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    if not len(X): return np.zeros(0, int)
    pr = cKDTree(X).query_pairs(r, output_type="ndarray")
    G = coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(X), len(X))) if len(pr) else coo_matrix((len(X), len(X)))
    return connected_components(G, directed=False)[1]


def kandidaten(mesh, sweep=None, befunde=(), baum=None, fleck_band=None, komp=None, gesperrt=None):
    """Kisten aus unerklaerten Kantenpunkten + Finder-Flecken (Reihenfolge siehe Kopf). -> (kisten [dict(kasten, quelle, art, rang)], ohne_anker [dict], info)."""
    baum, S = baum or oberflaeche_baum(mesh); info = dict(kantenpunkte=0); K_, ohne = [], []
    PU = np.zeros((0, 3))
    if sweep is not None and len(sweep["P"]):
        P = np.asarray(sweep["P"], float); ref = np.asarray(sweep.get("ref", np.zeros(len(P), int)))
        d, tol, U = unerklaert(mesh, P, baum); PU, refU, dU = P[U], ref[U], d[U]
        lab = _komponenten(PU, KOMP_R); info.update(kantenpunkte=int(len(P)), tol_m=round(tol, 3), unerklaert=int(U.sum()), median_m=round(float(np.median(d)), 3))
        gute = [c for c in np.unique(lab) if (lab == c).sum() >= KOMP_MIN and len(set(refU[lab == c].tolist())) >= KOMP_REFS]
        # Buendel VEREINEN, deren Kisten sich bis auf KOMP_VEREIN_M naehern (Kanten EINES Teils - First, Traufe, Ortgang - sind an den Ecken oft erklaert
        # und zerfallen sonst in Einzellinien; eine Flaeche braucht >= 2 verbundene Kanten in derselben Kiste)
        bx = {c: (PU[lab == c].min(0), PU[lab == c].max(0)) for c in gute}; wurzel = {c: c for c in gute}
        def w_(c): return c if wurzel[c] == c else w_(wurzel[c])
        for i, c1 in enumerate(gute):
            for c2 in gute[i + 1:]:
                lo, hi = np.maximum(bx[c1][0], bx[c2][0]), np.minimum(bx[c1][1], bx[c2][1])
                if (lo - hi <= KOMP_VEREIN_M).all(): wurzel[w_(c2)] = w_(c1)
        gruppen_ = {}
        for c in gute: gruppen_.setdefault(w_(c), []).append(c)
        for cs in gruppen_.values():
            m = np.isin(lab, cs); n_ = int(m.sum()); nr = len(set(refU[m].tolist()))
            X = PU[m]
            teile = [X] if np.ptp(X, 0).max() <= KISTE_MAX_M else [X[np.all(np.floor(X / ZELLE_M) == z, 1)] for z in np.unique(np.floor(X / ZELLE_M), axis=0)]
            for Xt in teile:
                if len(Xt) < KOMP_MIN: continue
                dd, ii = baum.query(Xt)
                if dd.min() > ANBINDEN_M:
                    ohne.append(dict(art="unerklaert_ohne_anker", mitte=Xt.mean(0).round(2).tolist(), punkte=int(len(Xt)), abstand_modell_m=round(float(dd.min()), 2),
                                     grund=f"unerklaerte Fotokanten {dd.min():.2f} m vom Modell - kein Anker (Fremdobjekt oder freistehendes Teil); Fleck + Fotoauftrag"))
                    continue
                Y = np.vstack([Xt, S[ii[dd <= ANBINDEN_M + 0.5]]]); lo, hi = Y.min(0) - 0.3, Y.max(0) + 0.3
                c_ = 0.5 * (lo + hi); h_ = np.maximum(0.5 * (hi - lo), KISTE_MIN_M / 2); lo, hi = c_ - h_, c_ + h_      # Mindestgroesse: Anker rundum
                K_.append(dict(kasten=np.array([lo, hi]), art="kanten", rang=float(len(Xt) * nr), punkte=int(len(Xt)), fotos=nr,
                               quelle=f"unerklaerte Fotokanten {len(Xt)} Punkte aus {nr} Fotos um {Xt.mean(0).round(2).tolist()}"))
    from scipy.spatial import cKDTree
    bU = cKDTree(PU) if len(PU) else None; FA, FB = [], []
    FR = []
    for b in [b for b in befunde if b.get("art") == "befund_ort" and b.get("mitte")]:   # Befund-Register: belegter Ort, immer zuerst (Arbeitsliste)
        n_ = len(bU.query_ball_point(np.array(b["mitte"], float), FLECK_NAEHE_M)) if bU is not None else 0
        FR.append(dict(kasten=VK.kasten_aus_fleck(b, FLECK_RAND), art="befund", rang=float(n_), punkte=n_, befund_id=b.get("befund_id"),
                       quelle=f"Befund {b.get('befund_id')} ort {np.round(b['mitte'], 2).tolist()} ({b.get('ort_quelle')})" + (f" + {n_} unerklaerte Kantenpunkte" if n_ else "")))
    fl = [b for b in befunde if b.get("art") in FRAGT and b.get("mitte")]
    if fleck_band is not None:                                                   # 12.12.2026 Fleck -> Gestalt: nur ausgewaehlte Flecken (fleck_auswahl)
        fl, ab_, tr_ = fleck_auswahl(fl, fleck_band, mesh=mesh, komp=komp)
        info.update(fleck_band=round(fleck_band, 3), fleck_trichter=tr_, fleck_abgelehnt=ab_[:40])
    for b in fl:
        n_ = len(bU.query_ball_point(np.array(b["mitte"], float), FLECK_NAEHE_M)) if bU is not None else 0
        k = dict(kasten=VK.kasten_aus_fleck(b, FLECK_RAND), art="fleck", rang=float(b.get("schwere") or 0), punkte=n_, fleck_id=b.get("id"),
                 beschriftung=b.get("beschriftung"), koerperpaar=b.get("koerperpaar"), ausgewaehlt=fleck_band is not None,
                 quelle=f"Finder-Fleck {b['art']} {np.round(b['mitte'], 2).tolist()} S {b.get('schwere')}" + (f" + {n_} unerklaerte Kantenpunkte" if n_ else "")
                 + (f" - {b['beschriftung']}" if b.get("beschriftung") else ""))
        (FA if n_ >= KOMP_MIN else FB).append(k)
    reihe = sorted(FR, key=lambda k: -k["rang"]) + sorted(FA, key=lambda k: -k["rang"]) + sorted(K_, key=lambda k: -k["rang"]) + sorted(FB, key=lambda k: -k["rang"])
    out = []
    for k in reihe:
        if any(_ueberlapp(k["kasten"], o["kasten"]) > 0.5 for o in out): continue
        g_ = next((g for g in gesperrt or [] if g.get("kasten") and _ueberlapp(k["kasten"], np.asarray(g["kasten"], float)) > 0.5), None)
        if g_ is not None:                                                      # gepaartes Tor hat hier schon abgelehnt -> nicht wieder bauen (Fotoauftrag)
            ohne.append(dict(art="formauftrag_offen", mitte=np.mean(k["kasten"], 0).round(2).tolist(), eingang=k["quelle"],
                             grund=f"FORMAUFTRAG OFFEN: gepaartes Tor lehnte diesen Kasten am {g_.get('zeit')} ab ({g_.get('grund')}) - neue Fotos noetig")); continue
        out.append(k)
    info.update(komponenten=len(K_), flecken_mit_kanten=len(FA), flecken_allein=len(FB), befunde_register=len(FR), ohne_anker=len(ohne))
    return out, ohne, info


def rauschband_fleck(pfad=None):
    """Band fuer EINEN Fleck = Rauschband der Schwere-SUMME (abweichung_bilanz.rauschband, tools/abweichung_rauschen.json band.summe_schwere). -> (band, hinweis)."""
    import abweichung_bilanz as AB
    b, h = AB.rauschband(pfad)
    return float((b or {}).get("summe_schwere") or 0.0), h


def koerper_komponenten(mesh):
    """Zusammenhangskomponenten des Modellnetzes mit Kisten-Diagonale >= KOERPER_MIN_M = Koerper. -> Liste dict(nr, name, lo, hi, netz)."""
    import trimesh
    lab = trimesh.graph.connected_component_labels(mesh.face_adjacency, node_count=len(mesh.faces)); K = []
    o = np.argsort(lab, kind="stable"); grenzen = np.flatnonzero(np.diff(lab[o])) + 1          # Flaechen je Komponente in EINEM Durchgang (tausende Zierteile)
    T = mesh.triangles; lo_f, hi_f = T.min(1), T.max(1)
    for f in np.split(o, grenzen):
        c = lab[f[0]]; lo, hi = lo_f[f].min(0), hi_f[f].max(0)
        if np.linalg.norm(hi - lo) < KOERPER_MIN_M: continue
        K.append(dict(nr=int(c), lo=lo, hi=hi, flaechen=f, mesh=mesh, diag=float(np.linalg.norm(hi - lo)),
                      name=f"Koerper{int(c)} (Mitte {np.round(0.5 * (lo + hi), 1).tolist()}, z {lo[2]:.1f}-{hi[2]:.1f})"))
    return K


def koerper_am_kasten(kasten, komp, rand=KOERPER_RAND_M):
    """Namen der Koerper, deren Oberflaeche den Kasten (+ rand) beruehrt (Gitter 5^3 im Kasten -> naechster Oberflaechenpunkt -> Abstand zum Kasten),
    groesste zuerst. Ein Koerper ist mindestens so gross wie der Fleck-Kasten selbst (Diagonale): eine VERBINDUNG ist kleiner als die Koerper, die sie
    verbindet - Steine/Quader/Fensterteile eines nicht verschmolzenen Netzes (Schwabentor 173145: 27996 Komponenten >= 1 m) sind keine Anschlusspartner."""
    import trimesh
    lo, hi = np.asarray(kasten, float); G = np.array([[x, y, z] for x in np.linspace(lo[0], hi[0], 5) for y in np.linspace(lo[1], hi[1], 5)
                                                     for z in np.linspace(lo[2], hi[2], 5)]); out = []; dmin = float(np.linalg.norm(hi - lo))
    for k in sorted(komp, key=lambda k: -k["diag"]):
        if k["diag"] < dmin: break
        if (k["lo"] - hi > rand).any() or (lo - k["hi"] > rand).any(): continue
        if "netz" not in k: k["netz"] = k["mesh"].submesh([k["flaechen"]], append=True)
        Q, _, _ = trimesh.proximity.closest_point(k["netz"], G)
        if float(np.linalg.norm(Q - np.clip(Q, lo, hi), axis=1).min()) <= rand: out.append(k["name"])
    return out


def fleck_auswahl(befunde, band, mesh=None, komp=None):
    """FLECK -> GESTALT, Auswahl (Kopf, Abschnitt 12.12.). -> (auswahl [Befund + koerperpaar, beschriftung, auswahl_grund], abgelehnt [dict(id, art, schwere,
    grund)], trichter {grund: anzahl}). Kriterien nur aus den Finder-Daten: Art, Klasse, Schwere gegen das Band, Bauteil-Zuordnung, beruehrte Koerper."""
    if komp is None and mesh is not None: komp = koerper_komponenten(mesh)
    aus, ab, tr = [], [], {}
    for b in befunde:
        if b.get("art") not in AUSWAHL_ARTEN or not b.get("mitte"): continue
        s = float(b.get("schwere") or 0); g = None; kp = []
        bt = list(b.get("bauteile") or ([b["bauteil"]] if b.get("bauteil") else []))
        if (b.get("klasse") or "modell") != "modell": g = f"klasse {b.get('klasse')} (kein Modellfehler: {b.get('klasse_grund') or 'Foto-Segmentierung'})"
        elif s < band: g = f"Schwere {s:.3f} unter Rauschband {band:.3f}"
        if g is None:
            kp = koerper_am_kasten(VK.kasten_aus_fleck(b, 0.0), komp) if komp else []
            if len(kp) < 2 and len(bt) >= 2 and not b.get("bauteil_vermerk"): kp = bt[:2]        # Elemente unter den Fleckpixeln (Finder element_ids)
            if len(kp) < 2 and len(bt) == 1 and not b.get("bauteil_vermerk"):
                g = f"gehoert Bauteil {bt[0]} (sicher zugeordnet, eigene Stufe / Skill bauteil-runde)"
        if g:
            ab.append(dict(id=b.get("id"), art=b.get("art"), schwere=round(s, 3), grund=g)); k_ = g.split(" ")[0]; tr[k_] = tr.get(k_, 0) + 1; continue
        name = (f"Verbindung fehlt zwischen {kp[0]} und {kp[1]}" if len(kp) >= 2 else
                f"Formauftrag aus triangulierten Fotokanten an {', '.join(bt) if bt else 'ohne Bauteil'}")
        aus.append(dict(b, koerperpaar=kp[:2], beschriftung=name, auswahl_grund=f"{b['art']} Klasse modell, Schwere {s:.3f} >= Band {band:.3f}, "
                                                                                 f"{'zwei Koerper' if len(kp) >= 2 else 'kein sicher zugeordnetes Bauteil'}"))
        tr["ausgewaehlt"] = tr.get("ausgewaehlt", 0) + 1
    aus.sort(key=lambda b: -float(b.get("schwere") or 0))
    return aus, ab, tr


def _in_kasten(b, lo, hi):
    m = np.asarray(b.get("mitte") or [np.nan] * 3, float); return bool(np.all(m >= lo) and np.all(m <= hi))


def gepaart_tor(alt, neu, teile, band, rand=GEPAART_RAND_M):
    """GEPAARTES TOR je gebautem Teil: alt/neu = Finder-JSON (dict mit befunde, kamera_liste) auf STL OHNE / MIT Teil, gleicher Fotosatz
    (tools/gepaart_messen.py-Prinzip). Teil bleibt nur, wenn die Schwere der FRAGT-Flecken im Teil-Kasten (+ rand) SINKT und dort kein NEUER Fleck
    (beliebige Art, Klasse modell, Schwere >= band, kein alter Fleck gleicher Art <= GEPAART_GLEICH_M) entsteht. -> Liste dict(name, ok, grund, ...)."""
    ka, kn = alt.get("kamera_liste"), neu.get("kamera_liste"); gepaart = ka is None or kn is None or sorted(map(str, ka)) == sorted(map(str, kn))
    FA = [b for b in alt.get("befunde") or [] if (b.get("klasse") or "modell") == "modell" and b.get("mitte")]
    FN = [b for b in neu.get("befunde") or [] if (b.get("klasse") or "modell") == "modell" and b.get("mitte")]
    out = []
    for t in teile:
        lo, hi = np.asarray(t["kasten"], float); lo, hi = lo - rand, hi + rand
        sa = round(sum(float(b.get("schwere") or 0) for b in FA if b["art"] in FRAGT and _in_kasten(b, lo, hi)), 3)
        sn = round(sum(float(b.get("schwere") or 0) for b in FN if b["art"] in FRAGT and _in_kasten(b, lo, hi)), 3)
        neue = [b for b in FN if _in_kasten(b, lo, hi) and float(b.get("schwere") or 0) >= band and not any(
            a["art"] == b["art"] and np.linalg.norm(np.asarray(a["mitte"], float) - np.asarray(b["mitte"], float)) <= GEPAART_GLEICH_M for a in FA)]
        if not gepaart: ok, g = False, f"Fotosatz nicht gepaart ({len(ka)} vs {len(kn)} Kameras) - kein Urteil"
        elif neue: ok, g = False, f"{len(neue)} neue(r) Fleck(e) ueber dem Band {band:.3f}: " + ", ".join(f"{b['art']} {np.round(b['mitte'], 1).tolist()} S {float(b['schwere']):.2f}" for b in neue[:3])
        elif not sn < sa: ok, g = False, f"Fleck-Schwere im Kasten sinkt nicht ({sa} -> {sn})"
        else: ok, g = True, f"Fleck-Schwere im Kasten {sa} -> {sn}, kein neuer Fleck ueber dem Band"
        out.append(dict(name=t.get("name"), fleck_id=t.get("fleck_id"), ok=ok, grund=g, schwere_alt=sa, schwere_neu=sn, neue=len(neue), gepaart=gepaart))
    return out


def gepaart_anwenden(J, ergebnis, gesperrt_pfad=None):
    """Tor-Ergebnis in das Stufen-JSON J: durchgefallene Teile von 'gebaut' nach 'gesperrt' (Generator baut sie nicht) + Befund 'formauftrag_offen'
    mit Fotoauftrag; gesperrt_pfad (luecken_gesperrt.json) haelt die Kaesten fuer kuenftige Laeufe fest. -> Zeilen 'FORMAUFTRAG OFFEN: ...'."""
    nein = {e["name"]: e for e in ergebnis if not e["ok"]}; J["gepaart"] = ergebnis; zeilen = []
    J["gesperrt"] = (J.get("gesperrt") or []) + [dict(b, gepaart=nein[b["name"]]) for b in J.get("gebaut") or [] if b.get("name") in nein]
    J["gebaut"] = [b for b in J.get("gebaut") or [] if b.get("name") not in nein]
    for b in J["gesperrt"][-len(nein):] if nein else []:
        fa = next((k.get("fotoauftrag") for k in J.get("kandidaten") or [] if k.get("name") == b["name"] and k.get("fotoauftrag")), None)
        z = f"FORMAUFTRAG OFFEN: {b.get('beschriftung') or b.get('name')} Kasten {b.get('kasten')} - gepaartes Tor: {b['gepaart']['grund']}"
        J.setdefault("befunde", []).append(dict(art="formauftrag_offen", fleck_id=b.get("fleck_id"), kasten=b.get("kasten"), grund=z,
                                                fotoauftrag=fa or "Fotoauftrag: Standpunkt aus dem Kandidaten (verbindung_kanten.fotoauftrag) - im Stufen-JSON 'kandidaten'"))
        zeilen.append(z)
    if gesperrt_pfad and nein:
        alt = []
        try: alt = json.load(open(gesperrt_pfad))
        except (OSError, ValueError): pass
        json.dump(alt + [dict(kasten=b.get("kasten"), grund=b["gepaart"]["grund"], zeit=time.strftime("%Y-%m-%d %H:%M:%S"), fleck_id=b.get("fleck_id"))
                         for b in J["gesperrt"][-len(nein):]], open(gesperrt_pfad, "w"), indent=1, ensure_ascii=False)
    return zeilen


def befunde_aus_register(objekt, pfad=None, nur=None):
    """Offene Befunde (REGISTER_STATUS) des Objekts mit Feld 'ort' (Schema befund_status.ort_fehler) -> Eingang dict(art='befund_ort', befund_id, mitte,
    kasten?). nur = Menge von Befund-IDs (Probelauf). Ungueltiger ort -> Fehler im Ergebnis (nie still). -> (eingang, fehler)."""
    import befund_status as BS
    try: d = BS.laden(pfad)
    except Exception as e: return [], [f"Befund-Register nicht lesbar: {type(e).__name__} {e}"[:200]]
    out, fe = [], []
    for b in d.get("befunde") or []:
        if b.get("objekt") != objekt or "ort" not in b or b.get("status") not in REGISTER_STATUS: continue
        if nur and b.get("id") not in nur: continue
        o = b["ort"]; f = BS.ort_fehler(o)
        if f: fe.append(f"{b.get('id')}: {'; '.join(f)}"); continue
        e = dict(art="befund_ort", befund_id=b.get("id"), ort_quelle=o.get("quelle"), text=(b.get("text") or "")[:120])
        if "kiste" in o:
            lo, hi = np.array(o["kiste"]["min"], float), np.array(o["kiste"]["max"], float); e.update(mitte=(0.5 * (lo + hi)).tolist(), kasten=[lo.tolist(), hi.tolist()])
        else: e["mitte"] = [float(v) for v in o["xyz"]]
        out.append(e)
    return out, fe


def _ueberlapp(k1, k2):
    lo, hi = np.maximum(k1[0], k2[0]), np.minimum(k1[1], k2[1]); v = np.prod(np.clip(hi - lo, 0, None))
    return float(v / max(min(np.prod(k1[1] - k1[0]), np.prod(k2[1] - k2[0])), 1e-9))


def null_kisten(mesh, kams, ray_fuer, kisten, sweep=None, baum=None, n=N_NULL, seed=1, proben=NULL_PROBEN):
    """NULLKONTROLLE (allgemein): Stellen mit ERKLAERTEN Kantenpunkten (Modellkante deckt die Fotokante; ohne Kantenstufe: Modellflaeche). Kiste +-1,5 m
    um die Stelle; in der Kiste + NULL_RAND_M darf KEIN unerklaerter Kantenpunkt liegen, Abstand >= NULL_ABSTAND_M zu den GEPRUEFTEN Kandidaten-Kisten.
    Gewaehlt nach Zahl der Kameras, die sie sehen (kiste_sichtbar), untereinander >= NULL_ABSTAND_M auseinander. -> [dict(kasten, quelle, kameras)].
    (Erster Echtlauf 08.12.: Abstand 4 m zu JEDEM unerklaerten Punkt liess am Schwabentor nur 1 Stelle uebrig - 8333 unerklaerte Punkte ueberall.)"""
    import trimesh
    from scipy.spatial import cKDTree
    baum = baum or oberflaeche_baum(mesh)[0]; weg = [np.mean(k["kasten"], 0) for k in kisten]; PU = np.zeros((0, 3))
    if sweep is not None and len(sweep["P"]):
        P = np.asarray(sweep["P"], float); d, tol, U = unerklaert(mesh, P, baum); C, PU = P[~U], P[U]; art = "erklaerte Fotokanten"
    else:
        C, _ = trimesh.sample.sample_surface(mesh, 3000, seed=seed); art = "Modellflaeche (keine Kantenstufe)"
    if weg and len(C):
        dw, _ = cKDTree(np.array(weg)).query(C); C = C[dw >= NULL_ABSTAND_M]
    if len(PU) and len(C):                                                   # kein unerklaerter Punkt in der Kiste (Chebyshev-Abstand)
        dU, _ = cKDTree(PU).query(C, p=np.inf); C = C[dU > 1.5 + NULL_RAND_M]
    if not len(C): return []
    rng = np.random.default_rng(seed); idx = rng.choice(len(C), min(proben, len(C)), replace=False); kand = []
    for i in idx:
        p = C[i]; k = np.array([p - 1.5, p + 1.5]); n_k = 0
        for c in kams:
            ray_, _ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0])
            if VK.kiste_sichtbar(c["k"], k, ray_)[0]: n_k += 1
        kand.append((n_k, p, k))
    out = []
    for n_k, p, k in sorted(kand, key=lambda x: -x[0]):
        if n_k < VK.FOTOS_MIN: break
        if any(np.linalg.norm(p - o["_p"]) < NULL_ABSTAND_M for o in out): continue
        out.append(dict(kasten=k, quelle=f"Nullstelle ({art}) {np.round(p, 2).tolist()}", kameras=n_k, _p=p))
        if len(out) >= n: break
    for o in out: o.pop("_p")
    return out


def klasse(seg, beleg):
    """AUSGABE-Klasse (nur Beschriftung, baut nichts anders): platte/wange (ebene Kanten), dach (Huelle mit waagerechter oberster Kante), koerper."""
    if beleg.get("dicke_m"):
        P = np.array([p for s_ in seg for p in (s_["a"], s_["b"])], float); _, _, Vt = np.linalg.svd(P - P.mean(0)); n = Vt[2]
        return "platte" if abs(n[2]) > 0.7 else "wange"
    top = max(seg, key=lambda s_: s_["a"][2] + s_["b"][2]); d = np.array(top["b"]) - np.array(top["a"])
    return "dach" if abs(d[2]) < 0.2 * np.linalg.norm(d) else "koerper"


# ---------------------------------------------------------------- (3)/(4) Kameras, Stichproben
def stichproben(mesh, kams, kasten, ray_fuer, log=print):
    """Ansichten EINMAL fuer alle sichtbaren Kameras vorbereiten (ansicht + Zeugenfilter), Stichproben als Namensmengen.
    'standard' = genau verbindung_kanten.ansichten_fuer (je Quelle <= QUELLE_MAX, nach Azimut, auf MAX_ANSICHTEN ausgeduennt).
    -> (V_alle, {name: set(nr)}, zaehlung)."""
    frei, nicht = [], {}
    for c in kams:
        ray_, _ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0])
        ok, grund, gr, pm = VK.kiste_sichtbar(c["k"], kasten, ray_)
        if ok: frei.append((c, gr))
        else: g_ = grund.split(" (")[0]; nicht[g_] = nicht.get(g_, 0) + 1
    q12 = VK.je_quelle(frei, kasten, VK.QUELLE_MAX); std = sorted(q12, key=lambda cg: cg[0]["az"])
    if len(std) > VK.MAX_ANSICHTEN: std = [std[i] for i in np.linspace(0, len(std) - 1, VK.MAX_ANSICHTEN).astype(int)]
    V, abgel = [], {}
    for c, gr in frei:
        ray_, m_ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0])
        v_, grund = VK.ansicht(c["nr"], c["k"], c["foto"], ray_, m_, kasten, quelle=c["foto"] if isinstance(c["foto"], str) else "")
        if v_ is None: abgel[grund] = abgel.get(grund, 0) + 1
        else: V.append(v_)
    V, zg = VK.zeugen_filtern(V); da = {v["nr"] for v in V}
    S = dict(alle=da, standard={c["nr"] for c, _ in std} & da, je_quelle={c["nr"] for c, _ in q12} & da)
    z = dict(kameras=len(kams), sichtbar=len(frei), nicht_sichtbar=nicht, abgelehnt=abgel, zeugen={k: v for k, v in zg.items() if k != "ausgeschlossen"},
             **{f"n_{k}": len(v) for k, v in S.items()})
    log(f"  Ansichten: {len(kams)} Kameras, {len(frei)} sehen die Kiste, vorbereitet {len(V)} (abgelehnt {abgel}); Stichproben "
        f"alle {len(S['alle'])} / standard {len(S['standard'])} / je_quelle {len(S['je_quelle'])}")
    return V, S, z


def _teil(V, S, name):
    return [v for v in V if v["nr"] in S[name]]


def kanten_messen(Vs, seg):
    """Je Kante in einer Stichprobe: Quote, sehend/stuetzend, Gruppen sehend/stuetzend (Gruppe stuetzt bei Mehrheit ihrer sehenden, >= FOTOS_MIN)."""
    out = []
    for s_ in seg:
        a, b = np.array(s_["a"], float), np.array(s_["b"], float)
        if len(Vs) < VK.FOTOS_MIN: out.append(dict(quote=0.0, n_sicht=0, n_stuetz=0, gruppen_sehend=0, gruppen_stuetzend=0, ok=False)); continue
        S, An = VK.stuetzung(Vs, a[None], b[None]); Bw = VK.bewerten(S, An, Vs); vis = np.nonzero(S[0])[0]
        g = VK.gruppen(np.array([Vs[k]["blick"] for k in vis])) if len(vis) else np.zeros(0, int); gs = 0; G = []
        for gg in sorted(set(g.tolist())):
            ks = [vis[i] for i in range(len(vis)) if g[i] == gg]; st = int(sum(An[0, k] >= VK.STUETZ_MIN for k in ks))
            mehr = len(ks) >= VK.FOTOS_MIN and st >= max(VK.FOTOS_MIN, 0.5 * len(ks)); gs += mehr
            G.append(dict(az=round(float(np.median([Vs[k]["az"] for k in ks]))), el=round(float(np.median([Vs[k]["el"] for k in ks]))), n=len(ks), stuetzt=st, mehrheit=bool(mehr)))
        out.append(dict(quote=round(float(Bw["quote"][0]), 3), n_sicht=int(Bw["n_sicht"][0]), n_stuetz=int(Bw["n_stuetz"][0]), n_gruppen_stuetzfotos=int(Bw["n_gruppen"][0]),
                        gruppen_sehend=len(G), gruppen_stuetzend=int(gs), gruppen=G, ok=bool(Bw["ok"][0])))
    return out


def _modellkanten(ray_, m_, a):
    """Modellkanten (Silhouette + Knick) des Netzes m_ in der Ansicht a (Ausschnitt, Arbeitsaufloesung) - wie verbindung_kanten.kanten_f1."""
    import abweichungsfinder as AF
    h, w = a["h"], a["w"]; f, cx, cy, R, t = a["f"], a["cx"], a["cy"], a["R"], a["t"]
    uu, vv = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5); dc = np.stack([(uu - cx) / f, (vv - cy) / f, np.ones_like(uu)], -1).reshape(-1, 3)
    dw = dc @ R; dw /= np.linalg.norm(dw, axis=1, keepdims=True); C = -R.T @ t
    fid = ray_.intersects_first(np.broadcast_to(C, dw.shape).copy(), dw).reshape(h, w); hit = fid >= 0
    if not hit.any(): return np.zeros((h, w), bool)
    Fn = np.asarray(m_.face_normals); V0 = np.asarray(m_.triangles[:, 0]); fh = fid[hit]; Dh = dw.reshape(h, w, 3)[hit]; nn = Fn[fh]
    den = (Dh * nn).sum(1); den[np.abs(den) < 1e-9] = 1e-9; tw = ((V0[fh] - C) * nn).sum(1) / den; dcz = dc.reshape(h, w, 3)[hit]
    depth = np.full((h, w), np.nan, np.float32); depth[hit] = tw * dcz[:, 2] / np.linalg.norm(dcz, axis=1)
    nrm = np.zeros((h, w, 3), np.float32); nrm[hit] = nn * -np.sign(den)[:, None]
    ms, mi, mw = AF.modellkanten(hit, depth, nrm); return ms | mi


def rueckprojektion_je_ansicht(mesh, teil_tm, V, tol=2):
    """Je Ansicht (einmal fuer alle; Stichproben = Teilmengen): Kanten-F1 ohne/mit Teil UND FLAECHENRAND-PROBE: die NEUEN Modellkanten des Teils
    (Silhouette/Flaechenraender, Em_mit ohne Em_ohne) tragen eine Fotokante (Hell-/Farbwechsel) haeufiger als dieselbe Linie +-VERSATZ_PX daneben
    (Kante statt Textur). -> (F0, F1, rand_auf, rand_neben) je Ansicht (nan = keine Bildaenderung)."""
    import cv2, trimesh
    neu = trimesh.util.concatenate([mesh, teil_tm]); _, f_alt = VK.ray_cache(mesh); _, f_neu = VK.ray_cache(neu)
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tol + 1, 2 * tol + 1)); n = len(V)
    F0, F1, RA, RN = (np.full(n, np.nan) for _ in range(4)); o = int(round(VK.VERSATZ_PX))
    def f1(Em, Ef):
        if not Ef.any() or not Em.any(): return np.nan
        rc = (Ef & cv2.dilate(Em.astype(np.uint8), ker).astype(bool)).sum() / Ef.sum(); pr = (Em & cv2.dilate(Ef.astype(np.uint8), ker).astype(bool)).sum() / Em.sum()
        return 2 * rc * pr / max(rc + pr, 1e-9)
    for j, a in enumerate(V):
        E0 = _modellkanten(*f_alt(a["rv"]), a); E1 = _modellkanten(*f_neu(a["rv"]), a); Ef = a["Ef"]
        F0[j], F1[j] = f1(E0, Ef), f1(E1, Ef)
        En = E1 & ~cv2.dilate(E0.astype(np.uint8), ker).astype(bool)
        if En.sum() >= 20:
            Ed = cv2.dilate(Ef.astype(np.uint8), ker).astype(bool); RA[j] = float(Ed[En].mean())
            RN[j] = float(min(Ed[np.roll(En, s_, axis=ax)].mean() for s_ in (o, -o) for ax in (0, 1)))
    return F0, F1, RA, RN


def tor(F0, F1, idx, RA=None, RN=None):
    """Rueckprojektions-Tor einer Stichprobe: Kanten-F1 im Mittel besser UND Mehrheit der Fotos mit Bildaenderung besser UND Flaechenrand-Probe in der
    Mehrheit der Fotos mit neuem Rand (Rand traegt Fotokante haeufiger als daneben)."""
    F0, F1 = F0[idx], F1[idx]; m = np.isfinite(F0) & np.isfinite(F1)
    if not m.any(): return dict(f1_ohne=None, f1_mit=None, fotos_besser=0, fotos_geaendert=0, tor=False)
    f0, f1 = float(np.mean(F0[m])), float(np.mean(F1[m])); d = F1[m] - F0[m]; ch = np.abs(d) > 1e-4; besser = int((d[ch] > 0).sum()); n_ = int(ch.sum())
    T = dict(f1_ohne=round(f0, 4), f1_mit=round(f1, 4), ansichten=int(m.sum()), fotos_besser=besser, fotos_geaendert=n_)
    ok = f1 > f0 and n_ > 0 and besser >= VK.TOR_MEHRHEIT * n_
    if RA is not None:
        ra, rn = RA[idx], RN[idx]; mr = np.isfinite(ra); rb = int((ra[mr] > rn[mr]).sum()); nr = int(mr.sum())
        T.update(rand_fotos=nr, rand_besser=rb, rand_auf=(round(float(np.mean(ra[mr])), 3) if nr else None), rand_neben=(round(float(np.mean(rn[mr])), 3) if nr else None))
        ok = ok and nr > 0 and rb >= VK.TOR_MEHRHEIT * nr
    T["tor"] = bool(ok); return T


def _freiraum(r, tm, V, S, null, log=print):
    """UND-Tor Freiraum (sehstrahl_freiraum.und_tor) auf der Stichprobe 'alle' (Modell OHNE Teil). Schreibt r['freiraum']; True = frei belegt.
    FREIRAUM aus -> True mit Vermerk (nie still). Fehler im Werkzeug -> False (sperrt, Grund im Ergebnis)."""
    if not FREIRAUM:
        r["freiraum"] = dict(ergebnis="aus", grund="RCPARK_LUECKEN_FREIRAUM=0"); return True
    try:
        import sehstrahl_freiraum as SF
        ok, fr = SF.und_tor(True, tm, _teil(V, S, "alle"))
    except Exception as e:
        r["freiraum"] = dict(ergebnis="fehler", grund=f"{type(e).__name__} {e}"[:200]); return False
    r["freiraum"] = {k: v for k, v in fr.items() if k != "je_kamera"}
    log(f"  FREIRAUM: {SF.kurz(fr) if 'ergebnis' in fr and 'zeugen' in fr else fr.get('ergebnis')}")
    if fr.get("ergebnis") == "ungesehen" and not FREIRAUM_UNGESEHEN_SPERRT:
        r["freiraum"]["hinweis"] = "ungesehen sperrt in dieser Stufe nicht (Verbindung liegt an einer Flaeche, dahinter keine Sehstrahlen) - Bild pruefen"
        return True
    return bool(ok)


# ---------------------------------------------------------------- Kiste pruefen
def kiste_pruefen(mesh, kasten, kams, ray_fuer, null=False, log=print):
    """Volle Pruefung einer Kiste. -> dict(entscheidung 'gebaut'|'unsicher'|'nicht_belegt'|'nicht_pruefbar', segmente, stichproben{...}, teil (Manifold|None), ...)."""
    import bauteile as BT, trimesh
    t0 = time.time(); V, S, z = stichproben(mesh, kams, kasten, ray_fuer, log)
    r = dict(kasten=np.round(kasten, 3).tolist(), ansichten=z, null=null)
    Vstd = _teil(V, S, "standard")
    if len(Vstd) < VK.FOTOS_MIN:
        r.update(entscheidung="nicht_pruefbar", grund=f"nur {len(Vstd)} Ansichten in der Standard-Stichprobe", segmente=[], laufzeit_s=round(time.time() - t0, 1)); return r
    try: E = VK.erkennen(mesh, kasten, Vstd, log=log)
    except ValueError as e:                                                  # keine Modellflaeche in der Kiste = kein Anker
        r.update(entscheidung="nicht_pruefbar", grund=f"keine Anker: {e}", segmente=[], laufzeit_s=round(time.time() - t0, 1)); return r
    seg = E["segmente"]
    r["segmente"] = [{k: s_[k] for k in ("stufe", "a", "b", "laenge_m", "n_sicht", "n_stuetz", "quote", "n_gruppen", "gruppen_az_el", "schnittwinkel_grad", "textur_anteil", "textur_paare") if k in s_} for s_ in seg]
    r["info"] = {k: E["info"].get(k) for k in ("anker", "ansichten", "bruecken_kandidaten", "stufe1_ok", "stufe1_beste", "stufe1_beste_verfeinert", "verworfen", "laufzeit_s")}
    if (null and not NULL_GANZE_STUFE) or not seg:
        sb = E["info"].get("stufe1_beste") or {}
        r.update(entscheidung="nicht_belegt" if not seg else "schein", laufzeit_s=round(time.time() - t0, 1),
                 grund=(f"keine Kante mit Mehrheit der sehenden Fotos (beste Hypothese {sb.get('n_stuetz')}/{sb.get('n_sicht')} Fotos, {sb.get('n_gruppen')} Gruppen; "
                        f"{len(E['info'].get('verworfen') or [])} nach Verfeinern verworfen)" if not seg else f"{len(seg)} Schein-Kante(n) in der Nullkontrolle"))
        if not null: r["fotoauftrag"] = VK.fotoauftrag(mesh, kasten, Vstd, seg)
        if null and seg: r["_V"] = V
        return r
    O = VK.Oberflaeche(mesh, kasten, rand=BT.KOERPER_ANSCHLUSS_M); ray0, _ = VK.ray_cache(mesh)[1]([0, 0, 0])
    teil, beleg = BT.koerper_aus_kanten(seg, naechster=lambda X: O.P[O.baum.query(X)[1]], ray=ray0, mesh_abstand=O.abstand)
    r["baustein"] = {k: v for k, v in beleg.items() if k not in ("gestalt_quelle",)}
    SP = {}
    if teil is not None:
        tm = trimesh.Trimesh(*BT.manifold_netz(teil)); F0, F1, RA, RN = rueckprojektion_je_ansicht(mesh, tm, V); nrs = [v["nr"] for v in V]
        r["koerper"] = {k: beleg.get(k) for k in ("volumen_m3", "masse_m", "masse_mm_h0", "n_flaechen", "n_dreiecke", "wasserdicht", "mindestmass_ok", "anschlusspunkte",
                                                  "anteil_im_modell", "dicke_m")}; r["teil"] = teil
    for name in STICHPROBEN:
        Vs = _teil(V, S, name); M_ = kanten_messen(Vs, seg); qmin = min(m["quote"] for m in M_)
        T_ = tor(F0, F1, np.array([nr in S[name] for nr in nrs]), RA, RN) if teil is not None else dict(tor=False, grund="Baustein baut nicht")
        SP[name] = dict(n=len(Vs), kanten=M_, quote_min=qmin, gruppen_sehend=max(m["gruppen_sehend"] for m in M_),
                        gruppen_stuetzend=min(m["gruppen_stuetzend"] for m in M_), rueckprojektion=T_,
                        ok=bool(qmin >= QUOTE_STICHPROBE and T_["tor"]))
    r["stichproben"] = SP
    gruende = [f"{n}: Quote {SP[n]['quote_min']:.2f}{' < ' + str(QUOTE_STICHPROBE) if SP[n]['quote_min'] < QUOTE_STICHPROBE else ''}, Tor "
               f"{'ok' if SP[n]['rueckprojektion'].get('tor') else 'ROT'} (F1 {SP[n]['rueckprojektion'].get('f1_ohne')} -> {SP[n]['rueckprojektion'].get('f1_mit')}, "
               f"besser {SP[n]['rueckprojektion'].get('fotos_besser')}/{SP[n]['rueckprojektion'].get('fotos_geaendert')}, Flaechenrand "
               f"{SP[n]['rueckprojektion'].get('rand_besser')}/{SP[n]['rueckprojektion'].get('rand_fotos')})" for n in STICHPROBEN]
    r["grund"] = "; ".join(gruende)
    r["klasse"] = klasse(seg, beleg)
    if teil is None:
        r.update(entscheidung="unsicher", grund=f"Baustein baut nicht (Grenze: {beleg.get('grund')})")
    elif all(SP[n]["ok"] for n in STICHPROBEN) and not _freiraum(r, tm, V, S, null, log):
        r.update(entscheidung="unsicher", grund=f"Freiraum aus Sehstrahlen: {r['freiraum'].get('ergebnis')} ({r['freiraum'].get('grund', '')}); " + r["grund"])
    elif all(SP[n]["ok"] for n in STICHPROBEN):
        P = np.asarray(teil.to_mesh().vert_properties)[:, :3]
        r.update(entscheidung="gebaut", teil=teil, punkte=np.round(P, 4).tolist(), gestalt_quelle=beleg.get("gestalt_quelle"), element=beleg.get("element"),
                 volumen_m3=beleg.get("volumen_m3"), dicke_m=beleg.get("dicke_m"))
    else:
        r.update(entscheidung="unsicher")
    if null:                                                                # Nullstelle: ein hier gebauter Koerper ist ein SCHEIN-KOERPER (Messgroesse)
        r["schein_linien"] = len(seg)
        if r["entscheidung"] == "gebaut": r["entscheidung"] = "schein_koerper"
        r.pop("teil", None)
    elif r["entscheidung"] != "gebaut":
        try: r["fotoauftrag"] = VK.fotoauftrag(mesh, kasten, Vstd, seg)
        except Exception as e: r["fotoauftrag"] = f"Fotoauftrag nicht berechnet: {type(e).__name__} {e}"[:200]
    r["laufzeit_s"] = round(time.time() - t0, 1); r["_V"] = V
    return r


def _am_rand(seg, kasten, rand):
    """Endpunkte gefundener Kanten, die naeher als rand an einer Kistenseite liegen (das Teil laeuft ueber die Kiste hinaus)."""
    lo, hi = np.asarray(kasten, float); P = np.array([p for s_ in seg for p in (s_["a"], s_["b"])], float).reshape(-1, 3)
    return P[np.any((P - lo < rand) | (hi - P < rand), axis=1)] if len(P) else P


def kiste_wachsend(mesh, kasten, kams, ray_fuer, log=print, null=False):
    """08.12.2026 (verbindung-stufe-1208): Kiste WAECHST mit den gefundenen Kanten. Eine Fleck-/Ort-Kiste (Mitte +- FLECK_RAND) schneidet das Teil oft ab
    (Kreislauf-Test: Traufe x 1,5 ausserhalb der Kiste x <= 1,3 -> Huelle ohne Traufe, Rueckprojektion schlechter, nichts gebaut; Lehre 08.12.: Kiste muss
    die Traufen enthalten). Ist das Ergebnis nicht 'gebaut' und liegt ein Kanten-Endpunkt naeher als WACHS_RAND_M an einer Kistenseite, wird die Kiste auf
    Kanten-Huelle + FLECK_RAND erweitert und neu geprueft (hoechstens WACHS_RUNDEN). Alle Runden stehen im Ergebnis (wachsen)."""
    kasten = np.asarray(kasten, float); verlauf = []
    for runde in range(WACHS_RUNDEN + 1):
        r = kiste_pruefen(mesh, kasten, kams, ray_fuer, null=null, log=log); seg = r.get("segmente") or []
        verlauf.append(dict(kasten=np.round(kasten, 3).tolist(), entscheidung=r["entscheidung"], kanten=len(seg)))
        rand = _am_rand(seg, kasten, WACHS_RAND_M)
        if r["entscheidung"] in ("gebaut", "schein_koerper", "schein") or not len(rand) or runde == WACHS_RUNDEN: break
        P = np.array([p for s_ in seg for p in (s_["a"], s_["b"])], float)
        neu = np.vstack([np.minimum(kasten[0], P.min(0) - FLECK_RAND), np.maximum(kasten[1], P.max(0) + FLECK_RAND)])
        if np.allclose(neu, kasten): break
        log(f"  KISTE WAECHST (Runde {runde + 1}): {len(rand)} Kanten-Endpunkte am Rand -> {np.round(neu, 2).tolist()}"); kasten = neu
    r["wachsen"] = verlauf; return r


# ---------------------------------------------------------------- Bilder
def bilder(r, kams, mesh, pfad_dir, tag, log=print):
    """>= BILDER_MIN Fotos aus >= BILDER_GRUPPEN_MIN Sehgruppen (je Gruppe bis 2 Quellen, stuetzende zuerst); rot = Modell (mit Teil, wenn gebaut), gruen = gefundene Kanten."""
    import trimesh, bauteile as BT
    V = r.get("_V") or []; seg = r.get("segmente") or []
    if not seg or not V: return []
    a, b = np.array(seg[0]["a"], float), np.array(seg[0]["b"], float); S, An = VK.stuetzung(V, a[None], b[None]); vis = np.nonzero(S[0])[0]
    if not len(vis): return []
    g = VK.gruppen(np.array([V[k]["blick"] for k in vis])); wahl = []
    G = sorted(set(g.tolist()), key=lambda gg: -int((g == gg).sum()))
    for runde in range(3):                                                  # erst je Gruppe eine Quelle, dann zweite, bis BILDER_MIN
        for gg in G:
            ks = sorted([vis[i] for i in range(len(vis)) if g[i] == gg], key=lambda k: (An[0, k] < VK.STUETZ_MIN, -abs(V[k]["el"])))
            qs = {VK.quelle_von(V[k]["nr"]) for k, _ in wahl if _ == gg}
            for k in ks:
                if VK.quelle_von(V[k]["nr"]) in qs or any(k == w for w, _ in wahl): continue
                wahl.append((k, gg)); break
        if len(wahl) >= BILDER_MIN and len({gg for _, gg in wahl}) >= min(BILDER_GRUPPEN_MIN, len(G)): break
    m_ = mesh; zeich = seg                                                  # rot = Modell OHNE Teil, gruen = Kanten des Koerpers (Flaechenraender) bzw. Fotokanten
    if r.get("teil") is not None:
        tm = trimesh.Trimesh(*BT.manifold_netz(r["teil"])); ang = tm.face_adjacency_angles; E_ = tm.face_adjacency_edges[ang > np.radians(10)]
        zeich = [dict(stufe=1, a=tm.vertices[e[0]].tolist(), b=tm.vertices[e[1]].tolist()) for e in E_]
    os.makedirs(pfad_dir, exist_ok=True); kasten = np.array(r["kasten"]); out = []
    for k, gg in wahl:
        c = next((c for c in kams if c["nr"] == V[k]["nr"]), None)
        if c is None: continue
        p = os.path.join(pfad_dir, f"{tag}_g{gg}_{V[k]['nr'][:40]}.jpg")
        t = f"{V[k]['nr'][:26]} G{gg} az{V[k]['az']:.0f} el{V[k]['el']:.0f} St {An[0, k]:.2f} {r['entscheidung']} rot=Modell gruen=Koerper"
        q = VK.ueberlagerung(c["k"], c["foto"], m_, kasten, zeich, p, titel=t)
        if q == p: out.append(dict(bild=p, gruppe=int(gg), nr=V[k]["nr"], stuetzung=round(float(An[0, k]), 2)))
    log(f"  Bilder {tag}: {len(out)} aus {len({o['gruppe'] for o in out})} Gruppen")
    return out


# ---------------------------------------------------------------- Stufe
def stufe(mesh, kams, sweep=None, befunde=(), max_kisten=MAX_KISTEN, n_null=N_NULL, bilder_dir=None, log=print, stl_dir=None, verschiebung=(0, 0, 0), massstab=87.0, auch_bei=None, null_bei=None, fleck_band=None, gesperrt=None):
    """Kern der Kettenstufe (ohne Dateien) -> dict(gebaut, befunde, nullkontrolle, kandidaten, eingang)."""
    t0 = time.time(); _, ray_fuer = VK.ray_cache(mesh); baum = oberflaeche_baum(mesh)
    K, ohne, info = kandidaten(mesh, sweep, befunde, baum, fleck_band=fleck_band, gesperrt=gesperrt)
    for q in auch_bei or []:                                                 # Diagnose (Probelauf, nicht in der Kette): Kiste um eine genannte Stelle mitpruefen
        q = np.asarray(q, float)
        K.insert(max_kisten, dict(kasten=VK.kasten_aus_fleck(dict(mitte=q.tolist()), FLECK_RAND), art="diagnose", rang=0.0, punkte=0,
                                  quelle=f"Diagnose-Stelle {q.tolist()} (--auch_bei, Probelauf)")); max_kisten += 1
        log(f"AUCH_BEI {q.tolist()}: Kiste {np.round(K[max_kisten - 1]['kasten'], 2).tolist()} wird zusaetzlich geprueft")
    log(f"EINGANG: {info} -> {len(K)} Kandidaten-Kisten, {len(ohne)} Buendel ohne Anker; geprueft werden {min(len(K), max_kisten)}")
    NK = null_kisten(mesh, kams, ray_fuer, K[:max_kisten], sweep, baum[0], n_null)
    for q in null_bei or []:                                                 # Beweislauf: zusaetzliche benannte Nullstellen (Quaderfugen je Seite, glatte Wand, Dach)
        q = np.asarray(q, float); NK.append(dict(kasten=np.array([q - 1.5, q + 1.5]), quelle=f"Nullstelle (benannt, --null_bei) {q.round(2).tolist()}", kameras=None))
    log(f"NULLKONTROLLE ({'Schein-KOERPER der ganzen Stufe' if NULL_GANZE_STUFE else 'Erstsuch-Linien (alt)'}): {len(NK)} Stellen: "
        f"{[n['quelle'] + ' (' + str(n['kameras']) + ' Kameras)' for n in NK]}")
    null = []
    for i, nk in enumerate(NK):
        log(f"== Nullkontrolle N{i + 1} {nk['quelle']} Kiste {np.round(nk['kasten'], 2).tolist()}")
        r = kiste_wachsend(mesh, nk["kasten"], kams, ray_fuer, log=lambda *x: None, null=True)
        sl = len(r.get("segmente") or []); sk = int(r["entscheidung"] == "schein_koerper")
        r.update(quelle=nk["quelle"], name=f"N{i + 1}", schein_linien=sl, schein_koerper=sk, schein=sk if NULL_GANZE_STUFE else sl); null.append(r)
        log(f"  -> {r['entscheidung']}, Schein-Koerper {sk}, Erstsuch-Linien {sl}{' (WARNUNG: Linien ohne Koerper)' if sl and not sk else ''}, "
            f"Ansichten {(r.get('ansichten') or {}).get('n_standard')} ({r.get('laufzeit_s')} s) {(r.get('grund') or '')[:160]}")
        if bilder_dir and sl: r["bilder"] = bilder(r, kams, mesh, bilder_dir, r["name"], log)
        r.pop("_V", None)
    auswertbar = [r for r in null if r["entscheidung"] != "nicht_pruefbar"]; schein = sum(r["schein"] for r in null)
    null_ok = len(auswertbar) >= n_null and schein == 0
    NC = dict(stellen=len(null), auswertbar=len(auswertbar), schein=schein, ok=null_ok, kisten=null,
              messgroesse="schein_koerper (ganze Stufe)" if NULL_GANZE_STUFE else "schein_linien (Erstsuche)",
              schein_koerper=sum(r["schein_koerper"] for r in null), schein_linien=sum(r["schein_linien"] for r in null))
    if NC["schein_linien"] and NULL_GANZE_STUFE:
        log(f"WARNUNG NULLKONTROLLE: {NC['schein_linien']} Erstsuch-Linien an Nullstellen (alte Zaehlung), davon Schein-Koerper {NC['schein_koerper']}")
    gepr, gebaut, befunde_out = [], [], []
    for i, k in enumerate(K[:max_kisten]):
        log(f"== Kandidat K{i + 1} {k['quelle']} Kiste {np.round(k['kasten'], 2).tolist()}")
        r = kiste_wachsend(mesh, k["kasten"], kams, ray_fuer, log=log); r.update(quelle=k["quelle"], name=f"K{i + 1}", eingang=k["art"], befund_id=k.get("befund_id"), fleck_id=k.get("fleck_id"), beschriftung=k.get("beschriftung"), koerperpaar=k.get("koerperpaar"))
        if r["entscheidung"] == "gebaut" and not null_ok:
            r.update(entscheidung="unsicher", grund=f"Nullkontrolle nicht bestanden ({schein} Schein-{'Koerper' if NULL_GANZE_STUFE else 'Linien'}, {len(auswertbar)}/{n_null} Stellen auswertbar); " + r.get("grund", ""))
            try: r["fotoauftrag"] = VK.fotoauftrag(mesh, np.asarray(r["kasten"], float), r.get("_V") or [], r.get("segmente") or [])   # nie Befund ohne Fotoauftrag
            except Exception as e: r["fotoauftrag"] = f"Fotoauftrag nicht berechnet: {type(e).__name__} {e}"[:200]
        log(f"  -> {r['entscheidung']} {r.get('klasse', '')}: {r.get('grund', '')} ({r.get('laufzeit_s')} s)")
        if bilder_dir and r.get("segmente"): r["bilder"] = bilder(r, kams, mesh, bilder_dir, r["name"], log)
        if stl_dir and r.get("teil") is not None:                            # Koerper als STL im Modellrahmen (mm, 1:87 = Meter * 1000/87, wie das Kettenmodell)
            import trimesh, bauteile as BT
            os.makedirs(stl_dir, exist_ok=True); tm = trimesh.Trimesh(*BT.manifold_netz(r["teil"]))
            tm.apply_translation(-np.asarray(verschiebung, float)); tm.apply_scale(1000.0 / massstab)
            r["stl"] = os.path.join(stl_dir, f"{r['name']}_{r['entscheidung']}_1-{massstab:.0f}.stl"); tm.export(r["stl"])
            log(f"  Koerper-STL {r['stl']} (wasserdicht {tm.is_watertight}, {(r.get('koerper') or {}).get('masse_mm_h0')} mm)")
        if r["entscheidung"] == "gebaut" and not (BAUEN or (FLECK_BAUEN and k.get("ausgewaehlt"))):
            r["entscheidung"] = "baubar"
            befunde_out.append(dict(art="luecke_baubar", befund_id=k.get("befund_id"), fleck_id=k.get("fleck_id"), freiraum=(r.get("freiraum") or {}).get("ergebnis"), mitte=np.mean(np.array(r["kasten"]), 0).round(2).tolist(), kasten=r["kasten"], eingang=k["quelle"],
                                    klasse=r.get("klasse"), koerper=r.get("koerper"), stl=r.get("stl"), grund=r.get("grund"),
                                    hinweis="alle Tore bestanden, aber NICHT gebaut (RCPARK_LUECKEN_BAUEN != 1): Bild ansehen - Fremdobjekt (Ausleger/Lampe) moeglich"))
        if r["entscheidung"] == "gebaut":
            gebaut.append(dict(name=r["name"], befund_id=k.get("befund_id"), fleck_id=k.get("fleck_id"), beschriftung=k.get("beschriftung"), koerperpaar=k.get("koerperpaar"), freiraum=(r.get("freiraum") or {}).get("ergebnis"), klasse=r["klasse"], kasten=r["kasten"], punkte=r["punkte"], gestalt_quelle=r["gestalt_quelle"], element=r["element"],
                               volumen_m3=r["volumen_m3"], dicke_m=r["dicke_m"], segmente=r["segmente"], koerper=r.get("koerper"), stl=r.get("stl")))
        elif r["entscheidung"] in ("unsicher", "nicht_belegt"):
            befunde_out.append(dict(art="luecke_unsicher" if r["entscheidung"] == "unsicher" else "luecke_nicht_belegt", befund_id=k.get("befund_id"), fleck_id=k.get("fleck_id"), freiraum=(r.get("freiraum") or {}).get("ergebnis"), mitte=np.mean(np.array(r["kasten"]), 0).round(2).tolist(),
                                    kasten=r["kasten"], eingang=k["quelle"], klasse=r.get("klasse"), grund=r.get("grund"), kanten=len(r.get("segmente") or []),
                                    fotoauftrag=r.get("fotoauftrag"),
                                    hinweis="Kandidat aus unerklaerten Fotokanten/Finder nicht in allen drei Stichproben/Toren belegt - nicht gebaut; Fleck + Fotoauftrag"))
        r.pop("_V", None); r.pop("teil", None); gepr.append(r)
    for k in K[max_kisten:]:
        befunde_out.append(dict(art="luecke_nicht_geprueft", mitte=np.mean(k["kasten"], 0).round(2).tolist(), eingang=k["quelle"],
                                grund=f"nach {max_kisten} Kisten Laufzeitgrenze (RCPARK_LUECKEN_KISTEN) - im naechsten Lauf/voller Lauf pruefen"))
    befunde_out += ohne
    if not null_ok:
        befunde_out.append(dict(art="luecken_nullkontrolle", grund=f"{schein} Schein-Kandidaten, {len(auswertbar)} von {n_null} Nullstellen auswertbar - Stufe baut nichts"))
    for r in gepr + null:
        r["kasten"] = np.round(np.asarray(r["kasten"], float), 3).tolist()
    return dict(gebaut=gebaut, befunde=befunde_out, nullkontrolle=NC, kandidaten=gepr, eingang=info, kandidaten_gesamt=len(K), laufzeit_s=round(time.time() - t0, 1))


def kameras_zaehlen(objp, obj, root):
    """ALLE Kameras laden (flaeche_ortho.kameras_laden ueber verbindung_kanten.kameras_laden) + 'geladen x von y' (y = K-Dateien mit Kamera)."""
    kams, n = VK.kameras_laden(objp, obj, root, True); y = 0
    for k in glob.glob(os.path.join(os.path.dirname(objp), "messprotokoll", "K-*.json")):
        try:
            c = json.load(open(k)).get("kamera"); y += isinstance(c, dict) and "rvec" in c
        except Exception: pass
    return kams, y


def sweep_laden(p):
    if not p or not os.path.exists(p): return None
    z = np.load(p, allow_pickle=False); return dict(P=z["P"], ref=z["ref"] if "ref" in z.files else np.zeros(len(z["P"]), int))


def gepaart_main(argv):
    """Unterbefehl 'gepaart': --alt Finder-JSON (STL ohne Teile) --neu Finder-JSON (STL mit Teilen) --luecken luecken_aus_kanten.json [--band B].
    rc 0 = alle Teile bestehen (oder nichts gebaut), 5 = mindestens ein Teil gesperrt (FORMAUFTRAG OFFEN), 2 = Eingabe fehlt."""
    ap = argparse.ArgumentParser(); ap.add_argument("--alt", required=True); ap.add_argument("--neu", required=True); ap.add_argument("--luecken", required=True)
    ap.add_argument("--band", type=float, default=None); a = ap.parse_args(argv)
    try: A_, N_, J = (json.load(open(p)) for p in (a.alt, a.neu, a.luecken))
    except (OSError, ValueError) as e: print(f"LUECKEN GEPAART: Eingabe fehlt ({e})", flush=True); return 2
    band = a.band if a.band is not None else rauschband_fleck()[0]
    E = gepaart_tor(A_, N_, J.get("gebaut") or [], band)
    for e in E: print(f"LUECKEN GEPAART {e['name']}: {'ok' if e['ok'] else 'GESPERRT'} - {e['grund']}", flush=True)
    zeilen = gepaart_anwenden(J, E, os.path.join(os.path.dirname(os.path.abspath(a.luecken)), "luecken_gesperrt.json"))
    for z in zeilen: print(z, flush=True)
    J["gepaart_quelle"] = dict(alt=a.alt, neu=a.neu, band=band, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))
    json.dump(J, open(a.luecken, "w"), indent=1, ensure_ascii=False, default=float)
    return 5 if zeilen else 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "gepaart": return gepaart_main(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("objekt")
    ap.add_argument("--stl"); ap.add_argument("--kanten", default="", help="sweep.npz der Kantenstufe (triangulierte Fotokanten)")
    ap.add_argument("--abweichungen", default=""); ap.add_argument("--aus", default=""); ap.add_argument("--bilder", default="")
    ap.add_argument("--max_kisten", type=int, default=MAX_KISTEN); ap.add_argument("--root")
    ap.add_argument("--auch_bei", default="", help="Diagnose/Probelauf: 'x,y,z;...' - den naechsten Kandidaten zusaetzlich pruefen (Kette ruft ohne)")
    ap.add_argument("--null_bei", default="", help="Beweislauf: zusaetzliche Nullstellen 'x,y,z;...' (Kiste +-1,5 m), Kette ruft ohne")
    ap.add_argument("--register", default="", help="Befund-Register (Standard tools/befunde_status.json bzw. RCPARK_BEFUNDE; 'aus' = ohne): offene Befunde mit 'ort'")
    ap.add_argument("--befund", default="", help="nur diese Befund-IDs aus dem Register (Komma)")
    ap.add_argument("--fleck_auswahl", default="ja", choices=("ja", "nein"), help="12.12.: Finder-Flecken nur nach fleck_auswahl (Band, Klasse, Bauteil-Stufe)")
    ap.add_argument("--ohne_dir", default="", help="Ordner fuer das STL OHNE Teile (gepaartes Tor); Standard: Ordner von --kanten, sonst --aus")
    a = ap.parse_args(argv)
    import fotokanten_tor as FK, eingabe_zaehlung as EZ
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = a.root or os.path.dirname(os.path.dirname(od))
    aus = a.aus or os.path.join(od, "audit"); os.makedirs(aus, exist_ok=True); pj = os.path.join(aus, "luecken_aus_kanten.json")
    stl = a.stl or os.path.join(root, obj.get("stl") or "")
    abw = a.abweichungen or next((p for p in (os.path.join(od, "audit", "abweichungen_liste.json"), os.path.join(od, "audit", "abweichungen.json")) if os.path.exists(p)), "")
    mesh = FK.stl_laden(stl, obj.get("stl_massstab", 87) / 1000.0); versch = [0.0, 0.0, 0.0]
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); versch = [-float(c[0]), -float(c[1]), -float(mesh.bounds[0, 2])]; mesh.apply_translation(versch)
    kams, y = kameras_zaehlen(objp, obj, root)
    print(f"KAMERAS geladen {len(kams)} von {y} (K-Dateien mit Kamera; Rest: ohne Bild/ungeprueft, siehe eingabe_zaehlung flaeche_ortho.kameras_laden)", flush=True)
    fehlt = [c["nr"] for c in kams if not (isinstance(c.get("foto"), str) and os.path.exists(c["foto"]))]
    EZ.lade([c["nr"] for c in kams], [c["nr"] for c in kams if c["nr"] not in set(fehlt)], "luecken_aus_kanten.fotos", audit=os.path.join(od, "audit"), was="Fotos",
            grund="Foto-Datei fehlt")
    sweep = sweep_laden(a.kanten)
    if sweep is None: print(f"WARNUNG LUECKEN: keine Kantenstufe ({a.kanten or 'kein --kanten'}) - Eingang nur Finder-Flecken", flush=True)
    befunde = (json.load(open(abw)).get("befunde") or []) if abw else []
    reg, reg_fe = ([], []) if a.register == "aus" else befunde_aus_register(os.path.basename(od), a.register or None, set(a.befund.split(",")) if a.befund else None)
    for f_ in reg_fe: print(f"WARNUNG LUECKEN Befund-Register: {f_}", flush=True)
    print(f"EINGANG: Kantenpunkte {0 if sweep is None else len(sweep['P'])} ({a.kanten}), Finder-Befunde {len(befunde)} ({abw or 'keine Datei'}), "
          f"Register-Befunde mit Ort {len(reg)} {[e['befund_id'] for e in reg][:10]}", flush=True)
    befunde = reg + befunde
    fband = None
    if a.fleck_auswahl == "ja":
        fband, fh = rauschband_fleck(); print(f"FLECK-AUSWAHL: Band je Fleck {fband:.3f} ({fh})", flush=True)
    gp = os.path.join(aus, "luecken_gesperrt.json"); gesperrt = []
    try: gesperrt = json.load(open(gp))
    except (OSError, ValueError): pass
    erg = dict(werkzeug="luecken_aus_kanten.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stl=stl, stl_sha1=hashlib.sha1(open(stl, "rb").read()).hexdigest(),
               verschiebung=versch, rahmen="Huellpunkte 'punkte' im Generatorrahmen = STL/Massstab minus verschiebung", kanten=a.kanten, abweichungen=abw,
               kameras=dict(geladen=len(kams), registriert=y, foto_fehlt=len(fehlt)),
               regel=dict(quote_stichprobe=QUOTE_STICHPROBE, stichproben=list(STICHPROBEN), quelle_max=VK.QUELLE_MAX, max_ansichten=VK.MAX_ANSICHTEN,
                          tor_mehrheit=VK.TOR_MEHRHEIT, n_null=N_NULL, max_kisten=a.max_kisten, komp_r=KOMP_R, komp_min=KOMP_MIN, komp_refs=KOMP_REFS),
               quelle_der_gestalt="unerklaerte triangulierte Fotokanten + Finder-Flecken -> verbindung_kanten.erkennen (Anker->Anker) -> bauteile.verbindung_aus_kanten")
    if not kams:
        erg.update(gebaut=[], befunde=[dict(art="luecken_nicht_pruefbar", grund="keine Kamera geladen")]); json.dump(erg, open(pj, "w"), indent=1, ensure_ascii=False, default=float)
        print("LUECKEN: keine Kamera - nichts pruefbar", flush=True); return 3
    R = stufe(mesh, kams, sweep, befunde, a.max_kisten, N_NULL, a.bilder or None, stl_dir=os.path.join(aus, "luecken_teile"), verschiebung=versch,
              massstab=float(obj.get("stl_massstab", 87)), auch_bei=[[float(x) for x in t.split(",")] for t in a.auch_bei.split(";") if t],
              null_bei=[[float(x) for x in t.split(",")] for t in a.null_bei.split(";") if t], fleck_band=fband, gesperrt=gesperrt)
    tr_ = (R.get("eingang") or {}).get("fleck_trichter")
    if tr_ is not None: print(f"FLECK-AUSWAHL TRICHTER: {tr_}", flush=True)
    for k in R["kandidaten"]:
        if k.get("beschriftung"): print(f"FLECK {k.get('fleck_id')}: {k['beschriftung']} -> {k['entscheidung']}", flush=True)
    if R["gebaut"]:                                                          # gepaartes Tor braucht das STL OHNE Teile (Finder alt/neu, gleicher Fotosatz)
        import shutil
        od_ = a.ohne_dir or (os.path.dirname(os.path.abspath(a.kanten)) if a.kanten else aus); os.makedirs(od_, exist_ok=True)
        R["stl_ohne"] = os.path.join(od_, "luecken_ohne.stl"); shutil.copyfile(stl, R["stl_ohne"])
        print(f"LUECKEN STL OHNE Teile fuer das gepaarte Tor: {R['stl_ohne']}", flush=True)
    for b in R["gebaut"]: b["punkte"] = (np.array(b["punkte"]) - np.array(versch)).round(4).tolist()      # Generatorrahmen
    erg.update(R); json.dump(erg, open(pj, "w"), indent=1, ensure_ascii=False, default=float)
    nk = R["nullkontrolle"]; n_ = lambda art: sum(b["art"] == art for b in R["befunde"])
    print(f"LUECKEN: {len(R['gebaut'])} gebaut, {n_('luecke_baubar')} baubar (Bauen aus), {n_('luecke_unsicher')} unsicher, {n_('luecke_nicht_belegt')} nicht belegt, {n_('luecke_nicht_geprueft')} nicht geprueft, "
          f"{n_('unerklaert_ohne_anker')} ohne Anker; Nullkontrolle {nk['auswertbar']}/{nk['stellen']} auswertbar, {nk['schein']} Schein-Kandidaten -> {pj} ({R['laufzeit_s']} s)", flush=True)
    for b in R["befunde"][:20]: print(f"LUECKEN BEFUND {b['art']}: {b.get('mitte', '')} {b.get('grund', '')}"[:400], flush=True)
    if not R["kandidaten"]: return 3
    return 0 if R["gebaut"] else 2


if __name__ == "__main__":
    sys.exit(main())
