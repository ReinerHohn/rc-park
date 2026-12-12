#!/usr/bin/env python3
"""hoehen_angleich.py <objekt.json> [--stl P] [--wolke P] [--kanten sweep.npz] [--aus audit/hoehen_angleich.json] [--bild PNG] [--nur-messen]
HOEHEN-ANGLEICH WAAGERECHTER BAUTEILE (Kettenstufe 'bauplan_hoehen', Auftrag 24.11.2026 nach dem Hoehensitz-Befund: Modell 1122 sitzt in der Hoehe kaum ueber
Zufall). Synonyme: Hoehe, z, Gesims, Traufe, Galerie, Umgang, Band, Sohlbank, Kaempfer, Uhr, Dachfuss, Vorbau-Dach, Hoehensitz, Hoehenfehler.

WARUM EINE EIGENE STUFE: Die Hoehen der waagerechten Bauteile setzen viele Stufen unabhaengig voneinander (LoD2-Wandoberkante, umgang_aus_fotos: Zone im auf die
Wandebene entzerrten Foto, traufe_aus_fotos: Kanten-Sweep, vorbauten_bauplan: Hoehenfeld je Zelle des Ebenen-Sweeps, rund_aus_umriss: Silhouette, wolke_rest: Baender
aus der Wolke, uhren_wandbild: Kreis im Wandbild). Jede hat ihre eigene Falle (Auskragungs-Falle: Punkt vor/hinter der Messebene wird um Versatz*tan(Blickhoehe)
falsch in z gelesen; Wandebene LoD2 statt gesetzter Wandlage; ANNAHME-Ersatzhoehen). Keine Stufe prueft ihr Ergebnis gegen die anderen Quellen. Diese Stufe prueft
am FERTIG GEBAUTEN Modell jede waagerechte Strukturlinie gegen ZWEI unabhaengige Quellen und gleicht nur an, wo beide dasselbe sagen.

VERFAHREN je Seite (Achse aus objekt.json seiten_konvention, Rahmen wie tools/hoehensitz.py):
 1. Linien: Spruenge der Aussenlage in z fuer Modell und dichte Wolke (hoehensitz.seite_messen, 1-m-Streifen, 5-cm-Zellen).
 2. LINIENZUG = Modell-Linien gleichen Vorzeichens in benachbarten Streifen (<= KETTE_DS) mit |dz| <= KETTE_DZ; nur Zuege ueber >= MIN_STREIFEN Streifen
    (ein Bauteil ist breiter als ein Streifen; Einzellinien sind Fugen/Rauschen).
 3. QUELLE WOLKE (3D, Mehrfoto-Triangulation): Verschiebungs-Abstimmung - fuer jedes delta in +-SUCH_DZ zaehlt, in wie vielen Streifen des Zuges eine Wolken-Linie
    gleichen Vorzeichens bei z + delta (+-VOTE_TOL) liegt. delta_wolke = beste Stimme (>= STUETZ_MIN der Streifen), mehrdeutig, wenn eine zweite Spitze
    (0,3..MAX_DZ neben der besten) >= MEHRDEUTIG der besten hat (zwei Gesimse untereinander).
 4. QUELLE FOTOKANTEN (KERNMETHODE, unabhaengig von der Wolke): triangulierte 3D-Kantenpunkte der Kantenstufe (tools/kantenstufe.py -> <daten>/kanten/sweep.npz)
    in der Aussenschale (Wolken-Aussenlage an der Wolken-Hoehe, <= KANT_SCHALE dahinter) und im t-Bereich des Zuges -> Hoehen-Histogramm um die Wolken-Hoehe. Eine
    waagerechte Kante ist eine Spitze (senkrechte Kanten verteilen sich gleichmaessig ueber z). Beleg, wenn bei z + delta_wolke eine Spitze >= KANT_PROM x Untergrund
    steht. NUR DATEN (25.11.2026): die Kantenspitze an der Stelle des Vormodells (frueher KANT_VORRANG) steht nur im Bericht - sie machte das Urteil vom Vormodell
    abhaengig (Tauschtest rot). Die Kantenpunkte sind 3D-trianguliert - KEINE Auskragungs-Falle.
    Ohne Kantenpunkte im Fenster (Kantenstufe hat dort nicht gesucht, z. B. ueber der LoD2-Wandoberkante): 'Fotokanten nicht abgedeckt' -> keine Aenderung.
 4b. 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 5): die FOTOKANTEN messen allein (kanten_spitze: staerkste echte Spitze im Fenster +-SUCH_DZ um die Linie,
    mehrdeutig = kein Beleg); die Wolke ist nur VETO: weicht sie > EINIG_M ab, formt sie nicht um, die Linie folgt dem Foto und traegt 'veto' (rot - Ursache klaeren).
    Unbelegte Linien sind keine Festpunkte mehr (Liste 'unbelegt' je Seite). Jede Korrektur traegt gestalt_quelle (Werkzeug hoehen_angleich, Fotozahl aus sweep.npz 'ref').
    Die Punkte 3/5 unten beschreiben den ALTEN Weg (Wolke zuerst, Mittel) - nur noch Geschichte.
 5. (alt) MESSUNG z_gemessen = z + Mittel beider Quellen, nur wenn Wolke UND Fotokanten belegt und |delta_wolke - delta_kanten| <= EINIG_M. ENTSCHEIDUNG (Guard): 'sitzt'
    bei |delta| < MIN_DZ (Anker), 'angleichen' bei MIN_DZ <= |delta| <= MAX_DZ (MAX_DZ = Suchweite der Linienpaarung des Hoehensitzes: weiter weg ist der Partner
    nicht eindeutig - lieber Befund als falsche Verschiebung). Sonst bleibt die Linie, Grund im JSON (nur Wolke / uneinig / mehrdeutig / nicht abgedeckt / zu weit /
    Faltung). Gleiche Beweislast fuer 'sitzt' und 'angleichen' (25.11.: die Wolke allein ist KEIN 'sitzt' mehr, sondern 'behalten').
    Alle nicht verschobenen Zuege sind ANKER (delta 0) und begrenzen jede Verschiebung.
 6. KORREKTUR = monotone Hoehenabbildung je Seite (stueckweise linear zwischen Ankern/Zuegen, Rampe RAMPE_M, im t-Bereich des Zuges mit Rampe T_RAMPE, nur in der
    Aussenschale SCHALE_M der Seite; Ecken = gewichtetes Mittel der Seiten). Faltungs-Guard: Steigung der Abbildung >= FALT_MIN, sonst wird der schwaechere
    Zug verworfen. Der Generator wendet sie als letzten Schritt an (bauteile.hoehen_aus_json -> Manifold.warp_batch); Beleg je Bauteil in elemente.json.
 6b. TRAUFE-GUARD (29.11.2026, Kette 1129b): eine Traufkante je Seite (Traufkasten aus Fotos, elemente.json) bleibt eine waagerechte Gerade - verbiegt die
    Abbildung sie um mehr als das Druckmindestmass, wird die Korrektur verworfen (ROT TRAUFE-GERADE, Traufe bleibt beim Fotomass); Generator prueft dasselbe.
 6c. KREIS-GUARD (06.12.2026, Befund ABW65 Nord-Uhr eifoermig): ein rundes Bauteil (Beleg-Feld 'kreis' in elemente.json, z. B. Uhr aus uhren_aus_json) bleibt
    ein Kreis - verschiebt die Abbildung seine Punkte ungleich um mehr als das Druckmindestmass, wird die Korrektur verworfen (ROT KREIS-RUND); Generator prueft dasselbe.
 6d. NACHBARKANTE (08.12.2026, Kurzkette 1208 22:05 Sued-Wandkopf 37,58 +0,28 auf die Traufe 37,89): liegt das Ziel z + dz <= KANT_FENSTER bei einer ANDEREN
    Bauteilhoehe (elemente.json, > EINIG_M von der eigenen Linie), misst die Spitze die Nachbarkante -> behalten + Anker 'verworfen' (nachbarkante()).
 7. BAUTEIL-ZUORDNUNG (nur Bericht): Elemente aus elemente.json, deren z-Werte (Felder/Text) <= ZUORD_M bei der Linie liegen.
 Basis: Ist das gemessene STL schon MIT einer frueheren Korrektur gebaut (Beleg 'Hoehenangleich' in elemente.json, STL neuer als das JSON), werden die
 Modellpunkte zuerst zurueckgerechnet (Fixpunkt) - die Stufe misst immer gegen den unkorrigierten Bau, kein Aufschaukeln.
Ausgabe: JSON {zeit, stl, kanten, schwellen, rahmen, seiten: {achse: {name, zuege: [...]}}, korrekturen: [...], anker: [...], n_angenommen};
 Bild (optional): je Seite Aufriss t x z mit den Zuegen (gruen angeglichen + Pfeil, grau Anker, orange nur Wolke, blau nur Kanten/uneinig, violett ohne Beleg).
Exit 0 = mindestens eine Korrektur angenommen (Neubau noetig), 2 = gerechnet, keine Korrektur, 1 = Aufruf/Daten falsch, 3 = keine Kantenpunkte (nur Bericht).
Umgebung: /media/oem/scan/venv-seg/bin/python -I (numpy, scipy, cv2; KEINE GPU), RAM ~0,7 GB, < 1 min CPU.
"""
import sys, os, json, time, argparse, re
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import gestalt_quelle as GQ   # 29.11.2026 Quelle als Feld: Korrektur traegt gestalt_quelle (Fotokanten), Wolke nur Veto

MIN_STREIFEN = 3; KETTE_DS = 2; KETTE_DZ = 0.20
VOTE_SCHRITT = 0.05; VOTE_TOL = 0.10; STUETZ_MIN = 0.5; MEHRDEUTIG = 0.8; MEHRDEUTIG_ABST = 0.3
MIN_DZ = 0.10; MAX_DZ = 1.0
PAAR_ANTEIL = 0.25   # 29.11.2026: Ober-/Unterkante EINES Bauteils sehen dieselben Fotos - die schwaechere Kante traegt >= 1/4 der staerkeren (synthetisch: Rauschen/Eckkanten < 5 %)
PARTNER_DZ = 1.0   # 29.11.2026: groesster Abstand Ober-/Unterkante EINES waagrechten Bauteils (Gesims, Band) fuer die Paar-Wertung = MAX_DZ (gleiche Herleitung)
# 25.11.2026 TAUSCHTEST-FIX (Lauf 1122ze rot +y:z8.65 'vormodell_plus' 8,947 statt 8,346; 1122zf 0 von 14 gruen): die MESSUNG (Datenhoehe einer Linie) ist von der
# ENTSCHEIDUNG (angleichen ja/nein, Guard MAX_DZ) getrennt. Gesucht wird in +-SUCH_DZ um das Vormodell, entschieden mit MAX_DZ - sonst verschwindet eine 0,7-m-Linie
# aus der Messung, sobald das Vormodell 0,3 m weiter weg liegt (Lauf 1122zf +x:z36.89 dz +0,72, 'vormodell_minus' 1,02 m > MAX_DZ). SUCH_DZ = MAX_DZ + Tauschtest-Versatz.
# SUCH_DZ (Messweite) = MAX_DZ + TT_VERSATZ, gesetzt unter TT_VERSATZ (Abschnitt Tauschtest)
KANT_BIN = 0.05; KANT_SCHALE = 1.0; KANT_MIN = 20; KANT_PROM = 2.0; KANT_FENSTER = 0.10      # KANT_VORRANG (1,5) 25.11.2026 entfernt: Urteil hing am Vormodell
# 05.12.2026 (Pruefung Klasse quellen_veto, Lauf 1204j): EINIG_M HERGELEITET statt Literal 0,15 - Uneinigkeit Wolke/Fotokante ist erst dann ein Widerspruch,
# wenn sie die gemeinsame Messaufloesung uebersteigt: Wolken-Stimme trifft auf +-VOTE_TOL, Kantenhistogramm hat KANT_BIN Klassenbreite, Kantenspitze wird im
# Fenster +-KANT_FENSTER gesucht -> quadratisch addiert (unabhaengige Fehler). Wert bleibt 0,150 m (Beleg: tools/schwellen_register.json).
EINIG_M = round(float(np.sqrt(VOTE_TOL ** 2 + KANT_BIN ** 2 + KANT_FENSTER ** 2)), 3)
EINIG_HERLEITUNG = "EINIG_M = sqrt(VOTE_TOL^2 + KANT_BIN^2 + KANT_FENSTER^2) (Messaufloesung Wolken-Stimme, Kantenhistogramm, Kantenfenster)"
RAMPE_M = 1.0; T_RAMPE = 1.0; SCHALE_M = (1.5, 3.0); FALT_MIN = 0.3; ZUORD_M = 0.3
ELEMENT_BELEG = "Hoehenangleich"


# ---------------------------------------------------------------- Linienzuege
def zuege(Lm, dz, geo, DZ):
    """Modell-Linien -> Linienzuege (Union-Find: gleiches Vorzeichen, Streifenabstand <= KETTE_DS, Hoehenabstand <= KETTE_DZ) mit >= MIN_STREIFEN Streifen."""
    n = len(Lm); par = list(range(n))

    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for a in range(n):
        for b in range(a + 1, n):
            if Lm[a][2] == Lm[b][2] and abs(Lm[a][0] - Lm[b][0]) <= KETTE_DS and abs(Lm[a][1] - Lm[b][1]) * DZ <= KETTE_DZ: par[f(a)] = f(b)
    grp = {}
    for a in range(n): grp.setdefault(f(a), []).append(a)
    out = []
    for idx in grp.values():
        st = sorted({Lm[k][0] for k in idx})
        if len(st) < MIN_STREIFEN: continue
        out.append(dict(idx=idx, vz=int(Lm[idx[0]][2]), streifen=st, zi=[float(Lm[k][1]) for k in idx], staerke=float(np.sum([Lm[k][3] for k in idx]))))
    return out


def wolke_stimme(zug, Lm, Lw, DZ):
    """Verschiebungs-Abstimmung gegen die Wolken-Linien -> dict(delta, stuetze, stuetze0, zweite, mehrdeutig) (delta in m, None ohne Mehrheit)."""
    W = {}
    for s, z, sg, _ in Lw: W.setdefault((s, sg), []).append(z * DZ)
    W = {k: np.asarray(v) for k, v in W.items()}
    zm = [(Lm[k][0], Lm[k][1] * DZ) for k in zug["idx"]]; ns = len(zug["streifen"])
    deltas = np.round(np.arange(-SUCH_DZ, SUCH_DZ + 1e-9, VOTE_SCHRITT), 3)      # Messweite (nicht der Entscheidungs-Guard MAX_DZ)

    def stimmen(d):
        hit = set(); off = []
        for s, z in zm:
            w = W.get((s, zug["vz"]))
            if w is None: continue
            e = w - (z + d); i = int(np.argmin(np.abs(e)))
            if abs(e[i]) <= VOTE_TOL: hit.add(s); off.append(d + e[i])
        return len(hit), off
    sc = np.array([stimmen(d)[0] for d in deltas], float)
    b = int(np.argmax(sc - 1e-3 * np.abs(deltas))); best = sc[b]
    st0 = stimmen(0.0)[0] / ns
    weit = (np.abs(deltas - deltas[b]) > MEHRDEUTIG_ABST) & (np.abs(deltas - deltas[b]) <= MAX_DZ)   # Konkurrenz um die GEFUNDENE Linie (+-MAX_DZ), nicht um das Vormodell
    zweite = float(sc[weit].max()) if weit.any() else 0.0
    if best / ns < STUETZ_MIN: return dict(delta=None, stuetze=round(best / ns, 3), stuetze0=round(st0, 3), zweite=round(zweite / ns, 3), mehrdeutig=False)
    d = float(np.median(stimmen(float(deltas[b]))[1]))
    return dict(delta=round(d, 3), stuetze=round(best / ns, 3), stuetze0=round(st0, 3), zweite=round(zweite / ns, 3), mehrdeutig=bool(zweite >= MEHRDEUTIG * best))


def kanten_hist(KP, ax, geo, t0, t1, r_aussen, zlo, zhi):
    """Hoehen-Histogramm der triangulierten Kantenpunkte in der Aussenschale der Seite (o >= r_aussen - KANT_SCHALE), t in [t0, t1] -> (h geglaettet, Mitten, n)."""
    import hoehensitz as HS
    i, sg, j, mitte = HS.seiten_rahmen(ax, geo["lo"], geo["hi"])
    o = (KP[:, i] - mitte) * sg
    m = (o > 0) & (o >= r_aussen - KANT_SCHALE) & (KP[:, j] >= t0) & (KP[:, j] <= t1) & (KP[:, 2] >= zlo) & (KP[:, 2] <= zhi)
    e = np.arange(zlo, zhi + KANT_BIN, KANT_BIN); h, _ = np.histogram(KP[m, 2], bins=e)
    hs = np.convolve(np.pad(h.astype(float), 1, mode="edge"), [0.25, 0.5, 0.25], mode="valid")
    return hs, 0.5 * (e[1:] + e[:-1]), int(m.sum())


def kanten_beleg(h, zc, z_alt, z_soll):
    """Spitze der Kantenpunkte bei z_soll (+-KANT_FENSTER, z_soll = Wolken-Hoehe) gegen den Untergrund -> dict(beleg, delta, ...).
    25.11.2026 (Tauschtest rot, Lehre 'zirkulaere Messung'): das URTEIL haengt nur an den Daten (Kantenspitze bei der Wolken-Hoehe). Frueher entschied zusaetzlich der
    Vergleich mit der Kantenspitze an der Stelle des VORMODELLS (z_alt, KANT_VORRANG): lag das Vormodell zufaellig auf einer Nachbarkante (Fuge, Gesimsoberkante),
    blieb die Linie, sonst wurde sie verschoben - dieselben Daten ergaben je nach Vormodell eine andere Endhoehe (1122ze +y:z8.65: 8,35 bzw. 8,95 m).
    k_alt (Spitze an der Modell-Hoehe) steht nur noch im Bericht ('bestaetigt_modell'); delta bleibt relativ zu z_alt (Datenhoehe = z_alt + delta)."""
    if not len(h) or h.sum() < KANT_MIN: return dict(beleg=False, grund="Fotokanten nicht abgedeckt", n=int(h.sum()) if len(h) else 0)
    bg = max(1.0, float(np.median(h)))
    w = np.abs(zc - z_soll) <= KANT_FENSTER; a = np.abs(zc - z_alt) <= KANT_FENSTER
    k_neu = float(h[w].max()) if w.any() else 0.0; k_alt = float(h[a].max()) if a.any() else 0.0
    bm = bool(k_alt >= KANT_PROM * bg and abs(z_soll - z_alt) > KANT_FENSTER)
    if k_neu < KANT_PROM * bg:
        return dict(beleg=False, grund=f"keine Kantenspitze bei der Wolken-Hoehe ({k_neu:.0f} < {KANT_PROM:g} x Untergrund {bg:.0f})" + (f"; Kantenspitze {k_alt:.0f} an der Modell-Hoehe (nur Bericht)" if bm else ""),
                    k_neu=k_neu, k_alt=k_alt, untergrund=bg, bestaetigt_modell=bm)
    ii = np.nonzero(w)[0]; p = ii[int(np.argmax(h[ii]))]
    # ECHTE SPITZE (ersetzt den Vormodell-Vergleich, datenbezogen): das Maximum im Fenster muss ein lokales Maximum des ganzen Histogramms sein - steigt es zum
    # Fensterrand hin weiter an, liegt die Kante NEBEN der Wolken-Hoehe (Flanke einer Nachbarkante, Probe B: Kanten 13,6 / Wolke 13,4 -> sonst 'einig' -0,47)
    if (p > 0 and h[p - 1] > h[p]) or (p + 1 < len(h) and h[p + 1] > h[p]):
        return dict(beleg=False, grund=f"Kantenspitze liegt neben der Wolken-Hoehe (Flanke bei z {zc[p]:.2f}, steigt nach aussen)", k_neu=k_neu, k_alt=k_alt, untergrund=bg, bestaetigt_modell=bm)
    nb = np.arange(max(0, p - 2), min(len(h), p + 3))
    zp = float(np.average(zc[nb], weights=np.maximum(h[nb] - bg, 1e-6)))
    return dict(beleg=True, delta=round(zp - z_alt, 3), z=round(zp, 3), k_neu=k_neu, k_alt=k_alt, untergrund=bg, bestaetigt_modell=bm)


def kanten_spitze(h, zc, z_alt, such=None, z_partner=None):
    """29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 5 'Wolke zuerst'): die FOTOKANTEN messen allein - gesucht wird NICHT mehr an der Wolken-Hoehe.
    Kandidaten = echte Kantenspitzen (lokales Maximum >= KANT_PROM x Untergrund) im Fenster z_alt +- such (Vorgabe SUCH_DZ), je Kandidat die Verschiebung dz.
    z_partner (andere Kante DESSELBEN Bauteils, z. B. Gesims-Ober-/Unterkante): Wertung = min(Kante bei z_alt + dz, Kante bei z_partner + dz) - beide Kanten des
    Bauteils muessen im Foto stehen (das Bauteil verschiebt sich als Ganzes; die Hoehe des Bauteils kommt aus dem Vormodell nur als Suchmuster, das Ergebnis
    ist die Lage der Fotokante). Zweiter Kandidat >= MEHRDEUTIG x bester und > MEHRDEUTIG_ABST daneben = mehrdeutig (kein Beleg, Ursache klaeren).
    -> dict wie kanten_beleg (+ mehrdeutig, partner)."""
    such = SUCH_DZ if such is None else such
    if not len(h) or h.sum() < KANT_MIN: return dict(beleg=False, grund="Fotokanten nicht abgedeckt", n=int(h.sum()) if len(h) else 0)
    bg = max(1.0, float(np.median(h)))
    q = np.r_[-1.0, h, -1.0]; lok = [k for k in range(len(h)) if q[k + 1] >= q[k] and q[k + 1] >= q[k + 2] and h[k] >= KANT_PROM * bg and abs(zc[k] - z_alt) <= such]
    if not lok: return dict(beleg=False, grund=f"keine Fotokantenspitze im Fenster +-{such:g} m (>= {KANT_PROM:g} x Untergrund {bg:.0f})", untergrund=bg)
    def an(z):                                                       # Kantenstaerke bei z (+-KANT_FENSTER), 0 ausserhalb des Histogramms
        w = np.abs(zc - z) <= KANT_FENSTER; return float(h[w].max()) if w.any() else 0.0
    def paar(k):                                                     # beide Kanten des Bauteils, die schwaechere >= PAAR_ANTEIL der staerkeren (sonst Rauschen als Partner)
        hp = an(z_partner + zc[k] - z_alt); lo_, hi_ = min(h[k], hp), max(h[k], hp)
        return float(lo_) if hi_ > 0 and lo_ >= PAAR_ANTEIL * hi_ else 0.0
    wert = {k: (paar(k) if z_partner is not None else float(h[k])) for k in lok}
    b = max(lok, key=lambda k: wert[k])
    if wert[b] < max(KANT_PROM * bg, PAAR_ANTEIL * max(h[k] for k in lok)):     # Paar muss gegen die staerkste Kante im Fenster bestehen (Rauschpaare fallen weg)
        return dict(beleg=False, grund=f"Bauteilkanten (z {z_alt:.2f} und Partner {z_partner:.2f}) nicht beide im Foto (beste Wertung {wert[b]:.0f} < {KANT_PROM:g} x {bg:.0f})", untergrund=bg)
    zw = [k for k in lok if abs(zc[k] - zc[b]) > MEHRDEUTIG_ABST and wert[k] >= MEHRDEUTIG * wert[b]]
    if zw: return dict(beleg=False, mehrdeutig=True, grund=f"Fotokanten mehrdeutig: Spitzen bei z {zc[b]:.2f} und {zc[zw[0]]:.2f} (Ursache klaeren)", untergrund=bg)
    r = kanten_beleg(h, zc, z_alt, float(zc[b])); r["mehrdeutig"] = False; r["partner"] = None if z_partner is None else round(float(z_partner), 3)
    return r


def entscheiden(z_alt, d, ws, z_andere=()):
    """05.12.2026 (Lauf 1204j Sued z 19.644: Fotokantenspitze 18,66 auf der GEMALTEN Inschrift-Unterkante, Verdachung real 19,1..19,3, Wolke -0,44 richtig;
    Veto rot, trotzdem angenommen -> Verdachung 0,98 m nach unten gebaut). Entscheidung je Linie aus Fotokanten-Verschiebung d und Wolken-Stimme ws
    -> (ergebnis 'sitzt'|'angleichen'|'behalten', veto-dict oder None).
    VETO nur, wenn die Wolke etwas ueber DIESE Linie sagt: Stimme eindeutig, |ws.delta| <= MAX_DZ (Paarungsweite wie die Entscheidung) und die Wolkenlinie
    (z_alt + ws.delta) liegt keinem anderen Zug (z_andere: gleiche Seite, gleiches Vorzeichen, gemeinsame Streifen) naeher (1204j Nord z 11.119: Wolke +1,19
    -> 12,30 = Nachbarzug 12.322, Fehlalarm). Rotes Veto (|ws.delta - d| > EINIG_M) SPERRT die Korrektur: die Linie bleibt beim Vormodell ('behalten'), sie
    folgt dem Foto nicht blind - die Wolke formt dabei nichts (kein Wolkenwert wird gebaut), sie blockiert nur; das Veto bleibt rot (Ursache klaeren).
    Grenze: eine gemalte Kante (Schrift, Bild) ist an den Sweep-Tiefen nicht trennbar (1204j: Ausladung -0,07 m bei ~0,1 m Tiefenrauschen) - das Veto ist
    hier die einzige Sperre; Klaerung am Wandbild (linien_bauteile.durchgang_im_foto)."""
    wd = ws.get("delta") if ws else None
    vet = None
    if wd is not None and not ws.get("mehrdeutig") and abs(wd) <= MAX_DZ and abs(wd - d) > EINIG_M:
        zw = z_alt + wd
        if not any(abs(za - zw) < abs(z_alt - zw) for za in z_andere):
            vet = dict(art="hoehe", quelle="dichte Wolke", wert_m=round(wd - d, 3), grenze_m=EINIG_M, urteil="rot - Ursache klaeren",
                       text=f"Wolke {wd:+.2f} m gegen Fotokanten {d:+.2f} m (formt nicht um, sperrt die Korrektur)")
    if abs(d) < MIN_DZ: return "sitzt", vet
    if abs(d) > MAX_DZ or vet is not None: return "behalten", vet
    return "angleichen", None


def zug_kennung(ax, vz, t0, t1, z_foto):
    """Stabile Kennung je Linienzug fuer quellen_veto/rot_inventar: Seite, Vorzeichen, t-Bereich (1-m-Streifen) und die Hoehe der FOTOKANTE (Datenhoehe,
    unabhaengig vom Vormodell). Frueher 'Hoehenangleich <achse> z <Vormodell-z>' - jede angenommene Korrektur verschob z, Folgelauf = neue Kennung."""
    return f"Hoehenangleich {ax} Fotokante z {z_foto:.1f} t {t0:.0f}..{t1:.0f} vz {int(vz):+d}"


def kanten_fotos(KP, ax, geo, t0, t1, r_aussen, zlo, zhi):
    """Anzahl verschiedener Fotos (Spalte 4 = Referenzfoto der Kantenstufe, sweep.npz 'ref'), die die Kantenpunkte im Fenster tragen; None ohne Fotospalte."""
    if KP is None or KP.shape[1] < 4: return None
    import hoehensitz as HS
    i, sg, j, mitte = HS.seiten_rahmen(ax, geo["lo"], geo["hi"])
    o = (KP[:, i] - mitte) * sg
    m = (o > 0) & (o >= r_aussen - KANT_SCHALE) & (KP[:, j] >= t0) & (KP[:, j] <= t1) & (KP[:, 2] >= zlo) & (KP[:, 2] <= zhi)
    return int(len(np.unique(KP[m, 3]))) if m.any() else 0


# ---------------------------------------------------------------- Hoehenabbildung (auch vom Generator benutzt)
def ueberlappt(a, b):
    """t-Bereiche zweier Zuege (mit Rampe T_RAMPE) ueberlappen - nur dann begrenzt der eine die Verschiebung des anderen."""
    return a["t0"] - T_RAMPE < b["t1"] + T_RAMPE and b["t0"] - T_RAMPE < a["t1"] + T_RAMPE


def _seite_dz(P, s, korr, anker):
    """Verschiebung in z fuer die Punkte P einer Seite s (dict achse/i/sg/j/mitte/r_wand) aus ihren Korrekturen (stueckweise linear zwischen Nullpunkten)."""
    o = (P[:, s["i"]] - s["mitte"]) * s["sg"]; t = P[:, s["j"]]; z = P[:, 2]
    w_s = np.clip((o - (s["r_wand"] - SCHALE_M[1])) / (SCHALE_M[1] - SCHALE_M[0]), 0.0, 1.0)
    d = np.zeros(len(P))
    for q in korr:
        if q["achse"] != s["achse"]: continue
        z0, dz = float(q["z"]), float(q["dz"])
        nullen = [float(r["z"]) for r in list(anker) + list(korr) if r is not q and r["achse"] == s["achse"] and ueberlappt(r, q)]
        unten = max([z0 - abs(dz) - RAMPE_M] + [x for x in nullen if x < z0 - 1e-6]); oben = min([z0 + abs(dz) + RAMPE_M] + [x for x in nullen if x > z0 + 1e-6])
        tri = np.where(z <= z0, np.clip((z - unten) / max(1e-6, z0 - unten), 0, 1), np.clip((oben - z) / max(1e-6, oben - z0), 0, 1))
        wt = np.clip(np.minimum(t - (q["t0"] - T_RAMPE), (q["t1"] + T_RAMPE) - t) / T_RAMPE, 0, 1)
        d += dz * tri * wt
    return d, w_s


def verschiebung(P, J):
    """Hoehenverschiebung dz je Punkt (Modellrahmen, Meter) aus einem hoehen_angleich-JSON (nur angenommene Korrekturen). Ecken: gewichtetes Mittel der Seiten."""
    P = np.asarray(P, float); korr = [q for q in J.get("korrekturen", []) if q.get("angenommen")]
    if not korr or not len(P): return np.zeros(len(P))
    num = np.zeros(len(P)); den = np.zeros(len(P))
    for s in J.get("seiten_rahmen", []):
        if not any(q["achse"] == s["achse"] for q in korr): continue
        d, w = _seite_dz(P, s, korr, J.get("anker", [])); num += w * d; den += w
    return num / np.maximum(1.0, den)


def verschoben(V, J):
    """Fuer Manifold.warp_batch: (n,3) -> (n,3) mit verschobenem z."""
    V = np.array(V, float, copy=True); V[:, 2] += verschiebung(V, J); return V


def json_korrekturen(J):
    """Angenommene Korrekturen eines hoehen_angleich.json als Menge (achse, z, dz) - Vergleichsgroesse zu bau_korrekturen."""
    return {(str(q.get("achse")), round(float(q["z"]), 3), round(float(q["dz"]), 3)) for q in (J or {}).get("korrekturen", []) if q.get("angenommen")}


def bau_korrekturen(elemente):
    """Korrekturen, die der Bau wirklich angewendet hat: Belege von bauteile.hoehen_aus_json in elemente.json (rolle 'korrektur', seite, z_vorher, dz)."""
    return {(str(e.get("seite")), round(float(e["z_vorher"]), 3), round(float(e["dz"]), 3)) for e in elemente or []
            if ELEMENT_BELEG in str(e.get("element", "")) and e.get("z_vorher") is not None and e.get("dz") is not None}


def zurueckrechnen(P, J, n_iter=6):
    """Umkehrung der Abbildung (Fixpunkt z_b = z - dz(t, z_b)); konvergiert, da die Steigung >= FALT_MIN."""
    Q = np.array(P, float, copy=True)
    for _ in range(n_iter):
        R = Q.copy(); Q[:, 2] = P[:, 2] - verschiebung(R, J)
    return Q.astype(np.float32)


# ---------------------------------------------------------------- Guard: Traufkante bleibt waagerechte Gerade (29.11.2026, Befund Kette 1129b)
# Fehlerklasse "Kante, die am Bau eine Gerade ist, wird aus uneinigen Messungen stueckweise gebaut": die Korrektur '+x z36.79 +0.89 m' (Nordwand-Oberkante) wirkt
# in der 3-m-Aussenschale ihrer Seite und im t-Bereich +-T_RAMPE - der reicht ueber die Ecke in den Traufueberstand der Nachbarseiten. Die West-Traufe (+y) wurde
# im +x-Drittel um 0,3..0,8 m gehoben (unten mehr als oben), sonst nicht -> Knick + Schraege. Die Traufe ist ein eigenes Bauteil aus Fotokanten
# (traufe_aus_fotos: EIN z je Seite = waagerechte Gerade); eine Abbildung, die sie stueckweise verbiegt, wird verworfen (Traufe bleibt beim Fotomass).
def traufe_aus_elementen(elemente):
    """Traufband aus den Traufkasten-Belegen (elemente.json, bauteile.traufkasten aus tools/traufe_aus_fotos.py): dict(z_lo, z_hi, ueberstand, n) oder None."""
    zs, ue, n = [], [], 0
    for e in elemente or []:
        if not str(e.get("element", "")).startswith("Traufkasten"): continue
        z_ = [float(e[k]) for k in ("z_wand", "z_oben", "z_unten") if isinstance(e.get(k), (int, float)) and not isinstance(e.get(k), bool)]
        if not z_: continue
        zs += z_; n += 1
        if isinstance(e.get("ueberstand"), (int, float)): ue.append(float(e["ueberstand"]))
    if not zs: return None
    return dict(z_lo=min(zs), z_hi=max(zs), ueberstand=max(ue) if ue else 1.0, n=n)


def traufe_schwelle():
    """HERGELEITET: kleinstes am Druck darstellbares Mass MINMM x SCALE (wie bauteile DRUCK_MIN, H0 0,8 mm x 87 = 0,07 m). Eine Abweichung der Traufkante von
    ihrer Geraden darunter ist im Modell nicht sichtbar; darueber ist sie eine gebaute Welle/Schraege, die keine Fotokante belegt (Befund 1129b: 0,3..0,8 m)."""
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


def traufe_rest(J, sr, traufe, n_t=81):
    """Abweichung der Traufkanten von ihrer waagerechten Geraden unter der Abbildung J: je Seite Linien laengs der ganzen Seite (Ecke +- Ueberstand) im
    Ueberstand (a 0 / halb / voll vor der Wand) auf Unterkante, Mitte, Oberkante des Traufbands; Rest = max |dz - Median(dz)| je Linie.
    Liefert dict(rest_max, seite, z, a)."""
    best = dict(rest_max=0.0, seite=None, z=None, a=None)
    if not traufe or not J.get("korrekturen"): return best
    ue = float(traufe["ueberstand"]); zl, zh = float(traufe["z_lo"]), float(traufe["z_hi"])
    for s in sr:
        quer = [r for r in sr if r["i"] == s["j"]]
        if not quer: continue
        kanten = [r["mitte"] + r["sg"] * r["r_wand"] for r in quer]
        t = np.linspace(min(kanten) - ue, max(kanten) + ue, n_t)
        for a in (0.0, 0.5 * ue, ue):
            for z in (zl, 0.5 * (zl + zh), zh):
                P = np.zeros((n_t, 3)); P[:, s["i"]] = s["mitte"] + s["sg"] * (s["r_wand"] + a); P[:, s["j"]] = t; P[:, 2] = z
                d = verschiebung(P, J); r_ = float(np.max(np.abs(d - np.median(d))))
                if r_ > best["rest_max"]: best = dict(rest_max=r_, seite=s["achse"], z=round(z, 2), a=round(a, 2))
    return best


def traufen_gerade_pruefen(korr, anker, sr, traufe, schwelle):
    """Guard: verbiegt die Abbildung eine Traufkante um mehr als 'schwelle' gegen ihre waagerechte Gerade, wird die Korrektur mit dem groessten Anteil verworfen
    (angenommen=False, Anker 'verworfen' = Linie bleibt beim Fotomass), bis die Traufe gerade bleibt. Liefert rote Meldungen (leer = nichts verworfen)."""
    meld = []
    if not traufe: return meld
    while True:
        an = [q for q in korr if q.get("angenommen")]
        R = traufe_rest(dict(korrekturen=an, anker=anker, seiten_rahmen=sr), sr, traufe)
        if not an or R["rest_max"] <= schwelle: return meld
        anteil = [(traufe_rest(dict(korrekturen=[q], anker=anker, seiten_rahmen=sr), sr, traufe)["rest_max"], k) for k, q in enumerate(korr) if q.get("angenommen")]
        _, k = max(anteil); q = korr[k]
        txt = (f"Traufkante {R['seite']} nicht mehr gerade (Rest {R['rest_max']:.2f} m > {schwelle:.3f} m = Druckmindestmass, z {R['z']}, a {R['a']}) - "
               f"Korrektur {q['achse']} z {q['z']:.2f} {q['dz']:+.2f} m wuerde die Traufe stueckweise verbiegen; Traufe bleibt beim Fotomass")
        q["angenommen"] = False; q["grund"] = q.get("grund", "") + " | VERWORFEN: " + txt
        anker.append(dict(achse=q["achse"], z=q["z"], t0=q["t0"], t1=q["t1"], fest="verworfen"))
        meld.append("ROT TRAUFE-GERADE: " + txt)


# ---------------------------------------------------------------- Guard: rundes Bauteil bleibt Kreis (06.12.2026, Befund ABW65 Nord-Uhr eifoermig)
# Fehlerklasse "Nachtraegliche Hoehenabbildung verformt ein Bauteil mit fester Form" (Geschwister des Traufe-Guards): die UNTERE TANGENTE der Nord-Uhr
# (Zug +x z 29.73 t 14.34..17.34, Lauf auto12051636) ist ein Sprung der Aussenlage in z wie eine Gesimskante; Fotokanten-Spitze 0,7 m hoeher, Wolke ohne Linie
# (kein Veto) -> Korrektur +0,695 angenommen, warp_batch schob die Unterseite des Zifferblatts hoch -> Ring unten weg, Uhr eifoermig. Ein rundes Bauteil baut
# Mitte/Radius aus seiner eigenen Fotomessung (uhren_wandbild: Kreis im Wandbild); verschiebt die Abbildung seine Punkte UNGLEICH um mehr als das Druckmindestmass,
# wird die Korrektur mit dem groessten Anteil verworfen (Kreis bleibt beim Fotomass). Form kommt aus dem Beleg-Feld 'kreis' (elemente.json), kein neues Mass.
# Test: tools/test_hoehen_kreis.py.
def kreise_aus_elementen(elemente):
    """Runde Bauteile aus elemente.json: Belege mit Feld 'kreis' = dict(mitte [x, y, z] Modellrahmen, n [nx, ny] Wandnormale, r) -> Liste dict(kreis, element)."""
    out = []
    for e in elemente or []:
        k = e.get("kreis") if isinstance(e, dict) else None
        if isinstance(k, dict) and all(x in k for x in ("mitte", "n", "r")): out.append(dict(k, element=str(k.get("element") or e.get("element", ""))[:60]))
    return out


def kreis_rest(J, kreis, n_r=6, n_w=24):
    """Ungleiche Verschiebung eines Kreises unter der Abbildung J: Punkte auf Ringen 0..r in der Kreisebene (Mitte + a t + b z, t waagerecht in der Wand);
    Rest = max |dz - Median(dz)| (gleichmaessiges Heben verformt nicht).
    10.12.2026 (Treppenturm-Haubenfuss schief, Kurzkette 030824): n mit 3 Komponenten und |n_z| > 0,5 = WAAGERECHTER Kreis eines Drehkoerpers (Achse senkrecht,
    mitte z .. z1 = Hoehenbereich): Ringe in mehreren Hoehen, Rest je Hoehe gegen den Median DIESER Hoehe (Heben/Strecken laengs der Achse verformt nicht)."""
    c = np.asarray(kreis["mitte"], float); r = float(kreis["r"]); n3 = np.asarray(kreis["n"], float)
    if len(n3) >= 3 and abs(float(n3[2])) > 0.5:
        z0_ = float(c[2]); z1_ = float(kreis.get("z1", z0_)); rest_ = 0.0
        for zh in np.linspace(z0_, z1_, max(2, int(np.ceil(abs(z1_ - z0_) / 0.25)) + 1)):
            w = np.linspace(0.0, 2 * np.pi, n_w, endpoint=False)
            Q = np.concatenate([np.c_[c[0] + rr * np.cos(w), c[1] + rr * np.sin(w), np.full(n_w, zh)] for rr in np.linspace(r / n_r, r, n_r)])
            d = verschiebung(np.r_[[[c[0], c[1], zh]], Q], J); rest_ = max(rest_, float(np.max(np.abs(d - np.median(d)))))
        return rest_
    nv = n3[:2]; tv = np.array([-nv[1], nv[0]]) / max(1e-9, float(np.linalg.norm(nv)))
    P = [c.copy()]
    for rr in np.linspace(r / n_r, r, n_r):
        for w in np.linspace(0.0, 2 * np.pi, n_w, endpoint=False):
            P.append(np.array([c[0] + rr * np.cos(w) * tv[0], c[1] + rr * np.cos(w) * tv[1], c[2] + rr * np.sin(w)]))
    d = verschiebung(np.array(P), J)
    return float(np.max(np.abs(d - np.median(d))))


def kreise_rund_pruefen(korr, anker, sr, kreise, schwelle):
    """Guard: verformt die Abbildung ein rundes Bauteil um mehr als 'schwelle' (ungleiche Verschiebung), wird die Korrektur mit dem groessten Anteil verworfen
    (angenommen=False, Anker 'verworfen' = Linie bleibt beim Vormodell), bis jeder Kreis rund bleibt. Liefert rote Meldungen (leer = nichts verworfen)."""
    meld = []
    for kr in kreise or []:
        while True:
            an = [q for q in korr if q.get("angenommen")]
            if not an: return meld
            rest = kreis_rest(dict(korrekturen=an, anker=anker, seiten_rahmen=sr), kr)
            if rest <= schwelle: break
            anteil = [(kreis_rest(dict(korrekturen=[q], anker=anker, seiten_rahmen=sr), kr), k) for k, q in enumerate(korr) if q.get("angenommen")]
            _, k = max(anteil); q = korr[k]
            txt = (f"rundes Bauteil '{kr.get('element', '')}' (Mitte z {float(kr['mitte'][2]):.2f}, r {float(kr['r']):.2f}) wuerde verformt (Rest {rest:.2f} m > {schwelle:.3f} m = "
                   f"Druckmindestmass) - Korrektur {q['achse']} z {q['z']:.2f} {q['dz']:+.2f} m trifft eine Kreislinie, keine waagerechte Kante; Kreis bleibt beim Fotomass")
            q["angenommen"] = False; q["grund"] = q.get("grund", "") + " | VERWORFEN: " + txt
            anker.append(dict(achse=q["achse"], z=q["z"], t0=q["t0"], t1=q["t1"], fest="verworfen"))
            meld.append("ROT KREIS-RUND: " + txt)
    return meld


def faltung_pruefen(korr, anker, achse):
    """Steigung der Abbildung zwischen benachbarten Kontrollpunkten einer Seite (Anker dz 0) >= FALT_MIN -> Liste verworfener Korrektur-Indizes."""
    weg = set()
    for k, q in enumerate(korr):
        if q["achse"] != achse or not q.get("angenommen", True): continue
        z0, dz = float(q["z"]), float(q["dz"])
        for r in list(anker) + [x for x in korr if x is not q and x.get("angenommen", True)]:
            if r["achse"] != achse or not ueberlappt(r, q): continue
            if r.get("fest", "unbelegt") == "unbelegt" and r not in korr: continue      # 29.11.2026: Vormodell-Linie ohne Fotomass ist kein Festpunkt (Quelle als Feld)
            zr, dr = float(r["z"]), float(r.get("dz", 0.0)) if r in korr else 0.0
            if abs(zr - z0) < 1e-6 or ((zr + dr) - (z0 + dz)) / (zr - z0) < FALT_MIN:
                weg.add(k if r not in korr or q["stuetze"] <= r["stuetze"] else korr.index(r))
    return sorted(weg)


# ---------------------------------------------------------------- Bauteil-Zuordnung (Bericht)
def element_hoehen(elemente):
    out = []
    for e in elemente or []:
        zs = []
        for k, v in e.items():
            if isinstance(v, (int, float)) and not isinstance(v, bool) and (k.startswith("z") or k.endswith("_z") or "_z" in k or k in ("traufe", "first", "hoehe", "mitte_z", "umgang_z0", "umgang_z1")): zs.append(float(v))
        for m in re.finditer(r"z\s*(-?\d+(?:\.\d+)?)(?:\s*\.\.\s*(-?\d+(?:\.\d+)?))?", str(e.get("element", ""))):
            zs.append(float(m.group(1)))
            if m.group(2): zs.append(float(m.group(2)))
        for m in re.finditer(r"(?:Traufe|Knick|Aussenkante|Wandanschluss|Spitze|Krempe)\s*z\s*(-?\d+(?:\.\d+)?)", str(e.get("element", ""))): zs.append(float(m.group(1)))
        if zs: out.append((str(e.get("element", ""))[:90], sorted(set(round(z, 2) for z in zs))))
    return out


def nachbarkante(z, d, eh):
    """08.12.2026 (Bestenliste RUECKSCHRITT kurz_20261208_220518, Sued-Traufe z 37-38 'gewachsen x10'): misst eine Linie z (Modellrahmen) eine Verschiebung d,
    deren Ziel z + d <= KANT_FENSTER bei einer ANDEREN Bauteilhoehe des Modells liegt (eh = element_hoehen, > EINIG_M von der eigenen Linie), dann gehoert die
    Fotokanten-Spitze zur Nachbarkante, nicht zu dieser Linie (Wandkopf 37,58 +0,28 -> Traufe 37,89: Traufkasten auf 3 cm zusammengedrueckt, Dachfuss gehoben).
    Die Messung kann zwei Kanten naeher als KANT_FENSTER nicht trennen, EINIG_M ist die eigene Messaufloesung - keine neue Schwelle.
    -> (z_kante, bauteil) der naechsten Nachbarkante oder None."""
    zt = z + d; best = None
    for name, zs in eh or []:
        for x in zs:
            if abs(x - zt) <= KANT_FENSTER and abs(x - z) > EINIG_M and (best is None or abs(x - zt) < best[0]): best = (abs(x - zt), x, name)
    return None if best is None else (best[1], best[2])


def zuordnen(z, eh):
    tr = [(min(abs(z - x) for x in zs), name) for name, zs in eh if min(abs(z - x) for x in zs) <= ZUORD_M]
    return [n for _, n in sorted(tr)[:3]]


# ---------------------------------------------------------------- Tauschtest (25.11.2026)
TT_VERSATZ = 0.3      # m: Vormodell fuer die Gegenprobe um +-0,3 m in z verschoben (ANNAHME: > 2 x EINIG_M, damit eine Toleranz aus der Quellen-Uneinigkeit es nicht schluckt)
TT_ZUORD_M = 0.25     # m: Zuordnung Linie <-> Linie im verschobenen Lauf (Modell-Lage z + versatz); der Zug-Median wandert, wenn sich Streifen anders verketten
                      # (1122zf: +x:z12.07 mit 0,1 m 'nicht gefunden'); < 2 x KETTE_DZ + Rand. Eine Fehlzuordnung misst eine ANDERE Datenlinie -> rot, nie falsch gruen.
SUCH_DZ = MAX_DZ + TT_VERSATZ   # Messweite der Wolken-Abstimmung (s. TAUSCHTEST-FIX oben): eine Linie, ueber die die Stufe entscheidet (|d| <= MAX_DZ), bleibt messbar, auch wenn das Vormodell TT_VERSATZ weiter weg liegt


def vormodell_tauschtest(L, KP, geo, eh, rahmen, seiten, versatz=TT_VERSATZ):
    """TAUSCHTEST (tools/tauschtest.py; Erkenntnis 25.11. 'Zirkulaere Messung'): die Stufe liest das VORMODELL (Modell-Linien des gebauten STL). Jede Linie, zu der sie eine
    Aussage aus den DATEN macht (Feld 'z_gemessen': Wolke UND Fotokanten einig - 'sitzt', 'angleichen', 'zu weit', Faltung), muss dieselbe GEMESSENE HOEHE auch dann
    ergeben, wenn das Vormodell um +-versatz in z verschoben ist - sonst folgt die Messung dem Vormodell (rot). Gegenproben je Linie: 'vormodell_plus'/'vormodell_minus' =
    z_gemessen der passenden Linie (gleiche Achse, t ueberlappt, z +- versatz) im verschobenen Lauf; ohne Beleg dort = rot (die Messung trug nur mit diesem Vormodell).
    Zusaetzlich (nur Vergleich, Warnung) bei 'angleichen': 'endhoehe_plus/minus' = Hoehe nach der Entscheidung (Guard MAX_DZ/Faltung duerfen anders entscheiden).
    25.11.2026: vorher war die Hauptgroesse die ENDHOEHE und 'sitzt' (Wolke allein) nur Warnung - 1122zf 0 von 14 gleich, 1122ze rot +y:z8.65.
    Toleranz = max(5 cm, 3 x halbe Uneinigkeit Wolke/Fotokanten). -> {groesse: Eintrag}."""
    import tauschtest as TT
    var = {}
    for nm, s_ in (("vormodell_plus", versatz), ("vormodell_minus", -versatz)):
        L2 = dict(L); PM = np.array(L["PM"], dtype=np.float32, copy=True); PM[:, 2] += np.float32(s_); L2["PM"] = PM
        var[nm] = (s_, messen(L2, KP, geo, eh, rahmen)[0])
    out = {}
    for ax, S in seiten.items():
        for e in S["zuege"]:
            if e.get("z_gemessen") is None: continue
            erg = e.get("ergebnis"); gegen = {}
            pp = erg in ("sitzt", "angleichen")       # nur Messungen, die die Stufe NUTZT, pruefen primaer; 'zu weit'/Faltung (Bericht) nur Vergleich - |d| > MAX_DZ liegt
                                                      # im verschobenen Lauf jenseits der Messweite SUCH_DZ = MAX_DZ + Versatz (1122zf +x:z36.51 +1,16 m)
            for nm, (s_, sv) in var.items():
                kand = [q for q in ((sv.get(ax) or {}).get("zuege") or []) if q["vorzeichen"] == e["vorzeichen"] and min(q["t1"], e["t1"]) > max(q["t0"], e["t0"])
                        and abs(float(q["z"]) - (float(e["z"]) + s_)) <= TT_ZUORD_M]    # naechste nach MODELL-Lage (nie nach dem Messwert - sonst gruen durch Auswahl)
                q = min(kand, key=lambda q: abs(float(q["z"]) - (float(e["z"]) + s_))) if kand else None
                zg_ = None if q is None else q.get("z_gemessen")
                gegen[nm] = dict(wert=zg_, prueft_primaer=pp, art="vormodell", ergebnis=None if q is None else q.get("ergebnis"),
                                 grund="Linie im verschobenen Vormodell nicht gefunden" if q is None else (None if zg_ is not None else "dort ohne Beleg: " + str(q.get("grund"))[:160]))
                if erg == "angleichen" and q is not None:
                    gegen[nm.replace("vormodell", "endhoehe")] = dict(wert=round(float(q["z"]) + float(q.get("dz") or 0.0), 3), prueft_primaer=False, art="entscheidung", ergebnis=q.get("ergebnis"))
            kb = (e.get("kanten") or {}).get("delta"); wd = (e.get("wolke") or {}).get("delta")
            st = abs(float(kb) - float(wd)) / 2.0 if kb is not None and wd is not None else None
            g = f"{ax}:z{e['z']:.2f}"
            out[g] = TT.gegenprobe("bauplan_hoehen", g, float(e["z_gemessen"]), gegen, streuung=st, quelle_tol="max(5 cm, 3 x halbe Uneinigkeit Wolke/Fotokanten)")
            out[g]["ergebnis"] = erg
    return out


# ---------------------------------------------------------------- Ablauf
def seite_linien(PM, PW, ax, geo, rw=None):
    """Wie hoehensitz.seite_messen, aber mit TOLERANTER gemeinsamer Maske (25.11.2026, Tauschtest): hoehensitz nimmt Linien nur in Zellen, die Modell UND Wolke belegen -
    verschiebt sich das Vormodell um 0,3 m, faellt eine Linie am Rand der Wolke (Dachfuss, Treppenturm-Oberkante) aus der Maske, die Messung verschwindet (1122zf
    -y:z36.39, +y:z37.69 'nicht gefunden'). Hier: Modell-Linien in Modellzellen, die hoechstens SUCH_DZ (in z) von einer Wolkenzelle entfernt sind, Wolken-Linien in
    Wolkenzellen hoechstens SUCH_DZ von einer Modellzelle - so weit sucht die Abstimmung ohnehin. -> (Lm, Lw, rm, rw)."""
    import hoehensitz as HS
    from scipy.ndimage import binary_dilation
    rm = HS.profil(PM, ax, geo, HS.MIN_MODELL)
    if rw is None: rw = HS.profil(PW, ax, geo, HS.MIN_WOLKE)
    k = int(round(SUCH_DZ / HS.DZ_M)); st_ = np.ones((1, 2 * k + 1), bool); fm, fw = np.isfinite(rm), np.isfinite(rw)
    return HS.linien(rm, fm & binary_dilation(fw, st_)), HS.linien(rw, fw & binary_dilation(fm, st_)), rm, rw


def partner_gegenprobe(zl, korr, anker=None, achse=None):
    """07.12.2026 PAAR-GEGENPROBE (Befund TOR131, Bestenlisten-Tor Sued-Laufgang z 36,6 rot gegen main1206d und Vorlauf, seit Kurzkette 1207 12:55).
    kanten_spitze misst eine Linie MIT ihrer Partnerkante (andere Kante desselben Bauteils) und nimmt an, das Bauteil verschiebe sich ALS GANZES. Die Partnerkante
    wird aber in ihrem eigenen Zug unabhaengig gemessen - und dort ist die Suche nicht symmetrisch (die eigene Kante muss eine Spitze sein, die Partnerkante nur
    >= PAAR_ANTEIL). Fall 1207 Sued (-x): Laufgang-Bruestung z 36,27 (Kante dort 57) wanderte per Paar (36,545 / 37,395) um +0,27 auf eine SCHWAECHERE Spitze (41,5),
    die Partnerkante z 37,12 fand selbst KEIN Paar ('nicht beide im Foto') und blieb stehen -> nur der Teil-Streifen t 14..20 wurde verformt (Zeltform der
    Bruestung, Oeffnungsunterkanten im Foto schraeg). Regel: eine Korrektur MIT Partner gilt nur, wenn die Partnerkante selbst dieselbe Verschiebung misst
    (Ergebnis angleichen oder sitzt, |dz - dz_partner| <= EINIG_M - dieselbe Messaufloesung wie das Wolken-Veto, keine neue Schwelle); sonst behalten
    (Linie bleibt beim Vormodell, Grund im JSON) und wird ANKER (fest 'verworfen', wie der Faltungs-Guard): sie ist gemessen, nur widerspruechlich - als
    unbelegte Linie liesse sie eine Nachbarkorrektur durch, die vorher an ihr scheiterte (Replay 1207 16:29 +y: 36,52 um +0,95 m angenommen). Zuege ohne
    Partner bleiben unberuehrt. Eintraege brauchen _i/_ip/_d/_k aus messen().
    -> Liste der neu verworfenen Eintraege (Zustand vor der Probe, keine Kaskade innerhalb eines Aufrufs)."""
    nach_i = {e.get("_i"): e for e in zl if e.get("_i") is not None}
    weg = []
    for e in zl:
        if e.get("ergebnis") != "angleichen" or e.get("_ip") is None: continue
        p = nach_i.get(e["_ip"])
        if p is None: continue
        dp = p.get("_d") if p.get("ergebnis") in ("angleichen", "sitzt") else None
        if dp is not None and abs(float(e["_d"]) - float(dp)) <= EINIG_M: continue
        weg.append((e, p, dp))
    for e, p, dp in weg:
        wie = (f"misst selbst {dp:+.2f} m (|{e['_d']:+.2f} - {dp:+.2f}| > {EINIG_M:g} m)" if dp is not None else
               f"ohne eigene Verschiebung ({p.get('ergebnis')}: {str(p.get('grund'))[:80]})")
        g = e["grund"] + f" | VERWORFEN: Partnerkante z {p['z']} desselben Bauteils {wie} - Bauteil wandert nur als Ganzes"
        e.update(ergebnis="behalten", grund=g)
        if e.get("_k") is not None and e["_k"] < len(korr): korr[e["_k"]].update(angenommen=False, grund=g)
        if anker is not None: anker.append(dict(achse=achse, z=e["z"], t0=e["t0"], t1=e["t1"], fest="verworfen")); e["_anker"] = True
    return [e for e, _, _ in weg]


def messen(L, KP, geo, eh, rahmen):
    """Alle Seiten -> (seiten-Bericht, korrekturen, anker, seiten_rahmen) im MODELLRAHMEN (Kamerarahmen minus rahmen)."""
    import hoehensitz as HS
    DZ = HS.DZ_M; PM, PW = L["PM"], L["PW"]; seiten, korr, anker, sr = {}, [], [], []
    for ax in L["achsen"]:
        Lm, Lw, rm, rw = seite_linien(PM, PW, ax, geo); unbelegt = []
        i, sg, j, mitte = HS.seiten_rahmen(ax, geo["lo"], geo["hi"])
        r_wand = float(np.nanmedian(rm)) if np.isfinite(rm).any() else 0.0
        sr.append(dict(achse=ax, i=i, sg=float(sg), j=j, mitte=float(mitte - rahmen[i]), r_wand=r_wand))
        zl = []; ZG_ = list(zuege(Lm, None, geo, DZ)); ZA_ = [float(HS.z_m(geo, float(np.median(g_["zi"])))) for g_ in ZG_]
        for i_z, (zg, z_alt) in enumerate(zip(ZG_, ZA_)):
            # Partner = naechste Kante mit anderem Vorzeichen in <= PARTNER_DZ, gemeinsame Streifen (andere Kante desselben Bauteils), sonst Einzelkante
            pk_ = [(abs(za - z_alt), ip_, za) for ip_, (g_, za) in enumerate(zip(ZG_, ZA_)) if g_ is not zg and g_["vz"] != zg["vz"] and 0.05 < abs(za - z_alt) <= PARTNER_DZ and set(g_["streifen"]) & set(zg["streifen"])]
            z_par = min(pk_)[2] if pk_ else None
            z_and = [za for g_, za in zip(ZG_, ZA_) if g_ is not zg and g_["vz"] == zg["vz"] and set(g_["streifen"]) & set(zg["streifen"])]   # Nachbarzuege (Veto-Zuordnung)
            t0 = float(geo["t0"][j] + min(zg["streifen"]) * HS.STREIF_M); t1 = float(geo["t0"][j] + (max(zg["streifen"]) + 1) * HS.STREIF_M)
            st = sorted(zg["streifen"])
            ws = wolke_stimme(zg, Lm, Lw, DZ)
            e = dict(z=round(z_alt - rahmen[2], 3), vorzeichen=zg["vz"], streifen=len(st), t0=round(t0 - rahmen[j], 2), t1=round(t1 - rahmen[j], 2),
                     wolke=ws, bauteile=zuordnen(z_alt - rahmen[2], eh))
            e["_i"] = i_z; e["_ip"] = min(pk_)[1] if pk_ else None; e["_d"] = None    # Paar-Gegenprobe (partner_gegenprobe), vor der Ausgabe entfernt
            # 25.11.2026 TAUSCHTEST-FIX: frueher galt eine Linie schon mit der Wolke ALLEIN als 'sitzt' (|delta| < MIN_DZ), fuer eine Verschiebung brauchte es aber Wolke
            # UND Fotokanten - ungleiche Beweislast zugunsten des Vormodells: lag das Vormodell 0,3 m daneben, blieb es mangels Fotokanten stehen (1122zf: 0 von 14 gleich).
            # Jetzt gilt fuer 'sitzt' und 'angleichen' derselbe Beleg (Wolke + Fotokanten an der WOLKEN-Hoehe); die Wolke allein ist 'behalten' (Anker, keine Aussage).
            # 29.11.2026 QUELLE ALS FELD (Tore-Audit Formverstoss 5, Nutzer 21:45 "Methode verbessern"): bisher WOLKE ZUERST - ohne Wolken-Mehrheit keine Messung, die
            # Fotokanten wurden nur an der Wolken-Hoehe gesucht und das Ergebnis war das MITTEL beider Quellen. Jetzt messen die FOTOKANTEN allein (Fenster um die Linie,
            # Aussenschale nur als Suchbereich); die Wolke ist nur noch VETO (Hoehe): weicht sie mehr als EINIG_M ab, wird nichts umgeformt, die Linie folgt dem Foto und
            # ist ROT - Ursache klaeren (Feld 'veto'). Gestalt-Quelle je Korrektur: gestalt_quelle (Werkzeug hoehen_angleich, Fotos der Kantenpunkte).
            k_lo, k_hi = int((z_alt - 0.5 - geo["z0"]) / DZ), int((z_alt + 0.5 - geo["z0"]) / DZ)
            seg = rw[st][:, max(0, k_lo):max(1, k_hi)]; segm = rm[st][:, max(0, k_lo):max(1, k_hi)]
            r_aussen = float(np.nanmedian(seg)) if np.isfinite(seg).any() else (float(np.nanmedian(segm)) if np.isfinite(segm).any() else r_wand)   # nur Suchbereich (Lage), kein Mass
            zlo_, zhi_ = z_alt - SUCH_DZ - PARTNER_DZ - 0.5, z_alt + SUCH_DZ + PARTNER_DZ + 0.5
            h, zc, nk = kanten_hist(KP, ax, geo, t0, t1, r_aussen, zlo_, zhi_) if KP is not None else (np.zeros(0), np.zeros(0), 0)
            kb = kanten_spitze(h, zc, z_alt, z_partner=z_par); nf = kanten_fotos(KP, ax, geo, t0, t1, r_aussen, zlo_, zhi_)
            e["kanten"] = dict({k: v for k, v in kb.items() if k != "beleg"}, n=nk, fotos=nf)
            if not kb["beleg"]: e.update(ergebnis="behalten", grund="kein Fotomass: " + kb["grund"]); zl.append(e); continue
            d = float(kb["delta"])                                       # MESSUNG nur aus den Fotokanten (nie gemittelt mit der Wolke)
            e["z_gemessen"] = round(z_alt + d - rahmen[2], 3); e["_d"] = d
            gq = GQ.messung("hoehen_angleich", n_fotos=nf if nf is not None else 0, achse=ax, z=round(z_alt + d - rahmen[2], 3), punkte=int(nk))
            erg_, vet_ = entscheiden(z_alt, d, ws, z_and)
            kenn = zug_kennung(ax, zg["vz"], e["t0"], e["t1"], z_alt + d - rahmen[2]); e["kennung"] = kenn
            if vet_: e["veto"] = vet_
            if erg_ == "sitzt": e.update(ergebnis="sitzt", grund=f"Fotokanten {d:+.2f} m < {MIN_DZ:g} m", gestalt_quelle=gq); anker.append(dict(achse=ax, z=e["z"], t0=e["t0"], t1=e["t1"], fest="sitzt")); zl.append(e); continue
            if abs(d) > MAX_DZ: e.update(ergebnis="behalten", grund=f"zu weit ({d:+.2f} m > {MAX_DZ:g} m)"); zl.append(e); continue
            nb_ = nachbarkante(e["z"], d, eh) if erg_ == "angleichen" else None
            if nb_ is not None:                                          # 08.12.2026: Ziel = andere Modellkante -> Messung gehoert dorthin (sichtbar, Anker, nie still)
                e.update(ergebnis="behalten", grund=f"Fotokanten {d:+.2f} m ({nf} Fotos) | VERWORFEN: Ziel z {e['z'] + d:.2f} liegt auf der Nachbarkante z {nb_[0]:.2f} "
                         f"({str(nb_[1])[:60]}) - die Spitze gehoert zu ihr, Bauteil fiele zusammen")
                korr.append(dict(achse=ax, z=e["z"], dz=round(d, 3), t0=e["t0"], t1=e["t1"], stuetze=ws["stuetze"], angenommen=False, grund=e["grund"], bauteile=e["bauteile"],
                                 gestalt_quelle=gq, kennung=kenn, nachbarkante=round(float(nb_[0]), 3)))
                anker.append(dict(achse=ax, z=e["z"], t0=e["t0"], t1=e["t1"], fest="verworfen")); e["_anker"] = True
                zl.append(e); continue
            if erg_ == "behalten":                                       # 05.12.2026: rotes Veto sperrt - Linie bleibt beim Vormodell, Korrektur nur als Bericht (Veto bleibt rot)
                e.update(ergebnis="behalten", grund=f"VETO ROT: Fotokanten {d:+.2f} m ({nf} Fotos) gegen Wolke {ws['delta']:+.2f} m > {EINIG_M:g} m - nicht angeglichen, "
                         "Linie bleibt beim Vormodell (Ursache klaeren: gemalte Kante/Nachbarkante?)")
                korr.append(dict(achse=ax, z=e["z"], dz=round(d, 3), t0=e["t0"], t1=e["t1"], stuetze=ws["stuetze"], angenommen=False, grund=e["grund"], bauteile=e["bauteile"],
                                 gestalt_quelle=gq, veto=vet_, kennung=kenn))
                zl.append(e); continue
            e.update(ergebnis="angleichen", dz=round(d, 3), grund=f"Fotokanten {d:+.2f} m ({nf} Fotos)", gestalt_quelle=gq); e["_k"] = len(korr)
            korr.append(dict(achse=ax, z=e["z"], dz=round(d, 3), t0=e["t0"], t1=e["t1"], stuetze=ws["stuetze"], angenommen=True, grund=e["grund"], bauteile=e["bauteile"],
                             gestalt_quelle=gq, kennung=kenn))
            zl.append(e)
        partner_gegenprobe(zl, korr, anker, ax)
        # 29.11.2026: eine NICHT belegte Linie ist KEIN Festpunkt mehr (sie ist Vormodell, keine Messung) - sie wird von der Abbildung mitgenommen. Frueher hielt sie
        # als Anker die gemessene Nachbarkorrektur per Faltungs-Guard fest (Audit: "VERWORFEN: Faltung" liess die Traufe ~0,7 m zu hoch). Bericht: Liste 'unbelegt'.
        for e in zl:
            if e.get("ergebnis") == "behalten" and not e.get("_anker"): unbelegt.append(dict(achse=ax, z=e["z"], t0=e["t0"], t1=e["t1"], fest="unbelegt"))
        seiten[ax] = dict(name=L["namen"][ax], zuege=zl, unbelegt=unbelegt)
    for ax in L["achsen"]:
        while True:
            weg = faltung_pruefen(korr, anker, ax)
            if not weg: break
            for k in weg:
                korr[k]["angenommen"] = False; korr[k]["grund"] += " | VERWORFEN: Faltung (unbelegte/sitzende Nachbarlinie zu nah, Steigung < %g)" % FALT_MIN
                anker.append(dict(achse=ax, z=korr[k]["z"], t0=korr[k]["t0"], t1=korr[k]["t1"], fest="verworfen"))
                for e in seiten[ax]["zuege"]:
                    if e.get("ergebnis") == "angleichen" and e["z"] == korr[k]["z"] and e["t0"] == korr[k]["t0"]: e.update(ergebnis="behalten", grund=korr[k]["grund"])
            # Faltung hat eine Partnerkante verworfen -> deren Gegenkante darf nicht allein wandern (Paar-Gegenprobe erneut, bis stabil)
            partner_gegenprobe(seiten[ax]["zuege"], korr, anker, ax)
    for S in seiten.values():
        for e in S["zuege"]:
            for k_ in [k_ for k_ in e if k_.startswith("_")]: e.pop(k_)
    return seiten, korr, anker, sr


def kontrollbild(pfad, seiten, geo, rahmen):
    import cv2
    px = 14; bilder = []
    farbe = dict(angleichen=(60, 170, 40), sitzt=(150, 150, 150))
    for ax, S in seiten.items():
        j = 1 if ax[1] == "x" else 0; nt = int(geo["nt"][j]); H = int((geo["hi"][2] - geo["z0"] + 2) * px); Wd = nt * px
        img = np.full((H + 30, max(Wd, 220), 3), 255, np.uint8)
        zy = lambda z: 30 + H - int((z + rahmen[2] - geo["z0"]) * px); tx = lambda t: int((t + rahmen[j] - geo["t0"][j]) * px)
        for zm in range(0, int(geo["hi"][2]) + 1, 5): cv2.line(img, (0, zy(zm)), (5, zy(zm)), (0, 0, 0), 1); cv2.putText(img, str(zm), (7, zy(zm) + 4), 0, 0.3, (0, 0, 0), 1)
        for e in S["zuege"]:
            g = e.get("ergebnis"); gr = e.get("grund", "")
            c = farbe.get(g) or ((40, 40, 220) if "Faltung" in gr else ((220, 120, 40) if ("odell-Hoehe" in gr or "MODELL" in gr or "uneinig" in gr) else ((40, 140, 240) if gr.startswith("nur Wolke") else (160, 60, 160))))
            cv2.line(img, (tx(e["t0"]), zy(e["z"])), (tx(e["t1"]), zy(e["z"])), c, 2)
            if g == "angleichen":
                xm = (tx(e["t0"]) + tx(e["t1"])) // 2; cv2.arrowedLine(img, (xm, zy(e["z"])), (xm, zy(e["z"] + e["dz"])), (0, 120, 0), 1, tipLength=0.3)
            elif e.get("wolke", {}).get("delta") is not None and g != "sitzt":
                cv2.line(img, (tx(e["t0"]), zy(e["z"] + e["wolke"]["delta"])), (tx(e["t1"]), zy(e["z"] + e["wolke"]["delta"])), (200, 200, 200), 1)
        n_a = sum(1 for e in S["zuege"] if e.get("ergebnis") == "angleichen")
        cv2.putText(img, f"{S['name']} ({ax}) Zuege {len(S['zuege'])} angeglichen {n_a}", (3, 14), 0, 0.38, (20, 20, 20), 1, cv2.LINE_AA)
        bilder.append(img)
    if not bilder: return
    hm = max(b.shape[0] for b in bilder); bilder = [np.vstack([b, np.full((hm - b.shape[0], b.shape[1], 3), 255, np.uint8)]) for b in bilder]
    B = np.hstack([np.hstack([b, np.full((hm, 8, 3), 255, np.uint8)]) for b in bilder]); leg = np.full((20, B.shape[1], 3), 255, np.uint8)
    cv2.putText(leg, "gruen angeglichen (Pfeil) | grau sitzt | orange nur Wolke (hellgrau: Wolken-Hoehe) | blau Kanten stuetzen Modell/uneinig | rot beide einig, Faltung verworfen | violett ohne Mehrheit", (4, 14), 0, 0.34, (20, 20, 20), 1, cv2.LINE_AA)
    cv2.imwrite(pfad, np.vstack([B, leg]))


def main(argv=None):
    import hoehensitz as HS
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--wolke"); ap.add_argument("--fotosatz"); ap.add_argument("--kanten")
    ap.add_argument("--aus"); ap.add_argument("--bild"); ap.add_argument("--nur-messen", action="store_true", help="JSON mit angenommen=false fuer alle Korrekturen (nur Bericht)")
    ap.add_argument("--n-wolke", type=int, default=HS.N_WOLKE); ap.add_argument("--n-modell", type=int, default=HS.N_MODELL)
    ap.add_argument("--ohne-tauschtest", action="store_true", help="keine Vormodell-Gegenprobe (Block 'tauschtest' fehlt -> Tauschtest-Tor: NICHT GEMESSEN = rot)"); a = ap.parse_args(argv)
    t_start = time.time()
    L = HS.laden(a)
    if isinstance(L, str): print(L); return 1
    rahmen = L["rahmen"]; aus = a.aus or os.path.join(L["audit"], "hoehen_angleich.json")
    # Basis: STL schon mit frueherer Korrektur gebaut? -> Modellpunkte zurueckrechnen (Kamerarahmen -> Modellrahmen -> zurueck -> Kamerarahmen)
    basis = "unkorrigiertes STL"
    if os.path.exists(aus):
        try:
            J0 = json.load(open(aus)); ep = os.path.join(L["root"], L["obj"].get("elemente") or "-")
            # 12.12.2026 KLASSE 'Frische per mtime' (Kurzkette 123534: fortgeschriebener Stand, JSON juenger als das STL -> 'unkorrigiert', Korrektur fiel aus dem
            # Bau): ob der Bau die Korrekturen des JSON traegt, sagt der INHALT - die Belege in elemente.json (seite, z_vorher, dz) - nicht die Dateizeit.
            im_bau = bau_korrekturen(json.load(open(ep))) if os.path.exists(ep) else set(); im_json = json_korrekturen(J0)
            if im_bau and im_bau != im_json:
                print(f"BASIS UNKLAR: Bau traegt {len(im_bau)} Hoehenkorrektur(en) {sorted(im_bau)}, {os.path.basename(aus)} nennt {sorted(im_json)} - keine Rueckrechnung, messe das STL wie gebaut (Ursache klaeren: elemente.json und JSON aus verschiedenen Laeufen?)")
            if im_bau and im_bau == im_json:
                PMm = L["PM"].astype(float) - rahmen; L["PM"] = (zurueckrechnen(PMm, J0) + rahmen).astype(np.float32)
                basis = f"zurueckgerechnet aus {os.path.basename(aus)} ({sum(1 for q in J0['korrekturen'] if q.get('angenommen'))} Korrekturen im Bau)"
        except Exception as ex: print(f"HINWEIS: frueheres {aus} nicht lesbar ({type(ex).__name__}: {ex}) - messe das STL wie gebaut")
    kp = a.kanten
    if not kp:
        import pfade
        kp = os.path.join(pfade.DATEN, os.path.basename(L["od"]), "kanten", "sweep.npz")
    KP = None
    if os.path.exists(kp):
        KZ = np.load(kp); KP = KZ["P"].astype(np.float32) + rahmen.astype(np.float32)   # ANNAHME (wie kantenstufe): Kantenpunkte im Modellrahmen des STL
        if "ref" in KZ.files and len(KZ["ref"]) == len(KP): KP = np.c_[KP, KZ["ref"].astype(np.float32)]   # 29.11.2026: Spalte 4 = Referenzfoto -> Fotozahl je Messung (gestalt_quelle)
    else: print(f"HINWEIS: keine Kantenpunkte ({kp}) - nur Bericht, keine Korrektur (zweite Quelle fehlt)")
    ep = os.path.join(L["root"], L["obj"].get("elemente") or "-"); eh = element_hoehen(json.load(open(ep))) if os.path.exists(ep) else []
    geo = HS.geo_aus(L["lo"], L["hi"])
    seiten, korr, anker, sr = messen(L, KP, geo, eh, rahmen)
    TT_ = None if a.ohne_tauschtest else vormodell_tauschtest(L, KP, geo, eh, rahmen, seiten)
    traufe = traufe_aus_elementen(json.load(open(ep))) if os.path.exists(ep) else None
    t_meld = traufen_gerade_pruefen(korr, anker, sr, traufe, traufe_schwelle())
    kreise = kreise_aus_elementen(json.load(open(ep))) if os.path.exists(ep) else []      # 06.12.2026 ABW65: runde Bauteile nicht verformen
    k_meld = kreise_rund_pruefen(korr, anker, sr, kreise, traufe_schwelle())
    for q in korr:
        if q.get("angenommen"): continue
        for e in seiten.get(q["achse"], {}).get("zuege", []):
            if e.get("ergebnis") == "angleichen" and e["z"] == q["z"] and e["t0"] == q["t0"]: e.update(ergebnis="behalten", grund=q["grund"])
    if a.nur_messen:
        for q in korr: q["angenommen"] = False
    n_ang = sum(1 for q in korr if q.get("angenommen"))
    erg = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), quelle="tools/hoehen_angleich.py (Mass aus triangulierten Fotokanten; dichte Wolke nur Hoehen-Veto, 29.11.2026)", stl=os.path.abspath(L["stl"]),
               kanten=os.path.abspath(kp) if KP is not None else None, basis=basis, rahmen=[round(float(x), 4) for x in rahmen], sek=round(time.time() - t_start, 1),
               schwellen=dict(min_streifen=MIN_STREIFEN, vote_tol=VOTE_TOL, stuetz_min=STUETZ_MIN, min_dz=MIN_DZ, max_dz=MAX_DZ, einig_m=EINIG_M, einig_herleitung=EINIG_HERLEITUNG, kant_prom=KANT_PROM,
                              such_dz=SUCH_DZ, kant_schale=KANT_SCHALE, rampe_m=RAMPE_M, t_rampe=T_RAMPE, schale_m=list(SCHALE_M), falt_min=FALT_MIN),
               seiten=seiten, seiten_rahmen=sr, korrekturen=korr, anker=anker, n_angenommen=n_ang,
               traufe_gerade=dict(traufe=traufe, schwelle=round(traufe_schwelle(), 4), schwelle_herleitung="Druckmindestmass MINMM x SCALE (bauteile DRUCK_MIN)",
                                  rot=t_meld, rest_nach=traufe_rest(dict(korrekturen=[q for q in korr if q.get("angenommen")], anker=anker, seiten_rahmen=sr), sr, traufe)),
               kreise_rund=dict(kreise=[k_.get("element") for k_ in kreise], schwelle=round(traufe_schwelle(), 4), rot=k_meld))
    if TT_ is not None: erg["tauschtest"] = TT_; erg["tauschtest_versatz_m"] = TT_VERSATZ
    os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    json.dump(erg, open(aus + ".tmp", "w"), indent=1, ensure_ascii=False); os.replace(aus + ".tmp", aus)
    if a.bild:
        try: kontrollbild(a.bild, seiten, geo, rahmen)
        except Exception as ex: print(f"HINWEIS: Kontrollbild nicht geschrieben ({type(ex).__name__}: {ex})")
    print(f"HOEHEN-ANGLEICH ({basis}; Kanten {'ja' if KP is not None else 'FEHLEN'}):")
    for ax, S in seiten.items():
        print(f"  {S['name']} ({ax}): {len(S['zuege'])} Linienzuege")
        for e in S["zuege"]:
            if e.get("ergebnis") == "sitzt": continue
            print(f"    z {e['z']:6.2f} ({e['streifen']} Streifen, t {e['t0']}..{e['t1']}) -> {e['ergebnis']}" + (f" dz {e['dz']:+.2f}" if e.get("dz") is not None else "")
                  + f": {e['grund']}" + (f" | {e['bauteile'][0]}" if e.get("bauteile") else ""))
    for g_, t_ in (TT_ or {}).items():
        if t_["status"] != "gruen": print(f"  TAUSCHTEST {t_['status'].upper()} {g_} ({t_['ergebnis']}): Endhoehe {t_['primaer']} | " + "; ".join(t_["gruende"])[:240])
    for m_ in t_meld + k_meld: print("  " + m_[:300])
    if TT_ is not None: print(f"  Tauschtest Vormodell +-{TT_VERSATZ} m: {sum(1 for t_ in TT_.values() if t_['status'] == 'gruen')} von {len(TT_)} belegten Linien gleich")
    print(f"{n_ang} Korrektur(en) angenommen -> {aus} ({erg['sek']} s)")
    if KP is None: return 3
    return 0 if n_ang else 2


if __name__ == "__main__":
    sys.exit(main())
