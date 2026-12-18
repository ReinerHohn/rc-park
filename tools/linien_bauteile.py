#!/usr/bin/env python3
"""linien_bauteile.py - WAAGERECHTE LINIEN-BAUTEILE (Gesims, Band, Verdachung, Balkenkopf-Reihe) aus Mehrfoto-Kanten (Kettenstufe 'bauplan_linien', 24.11.2026).
Synonyme: Gesims, Kranzgesims, Gurtgesims, Fries, Band, Steinband, Leiste, Verdachung, Fensterverdachung, Vordaechlein, Balkenkopf, Balkenkoepfe, Konsole,
Kragstein, waagerechte Kante, fehlende Kanten, fehlende_kanten_haufen, Linien-Feature.
Verwandt/Vorlaeufer: tools/kanten_features.py + tools/features_in_objekt.py (Skill linien-features, nur Hand); tools/sohlbank_aus_fotos.py (Auskragung gegen
die Blickschraege kappa, gerade() wird hier wiederverwendet); tools/hoehen_angleich.py (gleicht nur VORHANDENE waagerechte Linien an); tools/kantenstufe.py:178
(fehlende_kanten_haufen = Arbeitsliste, hier erstmals gelesen); Handstand modelle/schwab_v3_gen.py:230-232/267 (Gesims, Verdachung, Balkenkoepfe per foto_mass).

ANLASS (modelle/WEG_HAND_ZU_KETTE.md Punkt 5, verlorene_gewinner Punkte 7+8): Gesims Sued/West, Verdachung Sued und Balkenkoepfe fehlten in der Kette - keine
Stufe las die waagerechten Kantenhaufen. NUTZERENTSCHEID 24.11.: alle Masse aus Fotos (Hoehe, Ausladung, Stueckzahl, Teilung); fehlt ein Mass, erst weitere
Fotos messen, dann foto-abgeleiteter Wert als ANNAHME mit Herleitung - nie feste Zahl, nie Handwert. Linienhafte Bauteile NIE per Farbschwelle/Wolke.

VERFAHREN je Wand (art 'wand' aus <ebenen>/ebenen.json, tools/ebenen_bauplan.py):
 1. KANTEN: triangulierte Fotokanten der Wandebene (<ebene>/sweep.npz, Mehrfoto-Sweep mit Stabilkarten) in Wandkoordinaten u, z, w_rel (w_rel = Abstand vor der
    geneigten Wandebene a + b_u (u - u_ref) + c_z (z - z_ref)). Waagerechte Linie = z-Zeile (Z_BIN), deren belegte u-Zellen (U_ZELLE, >= 2 Punkte) einen Lauf
    >= RUN_MIN_M mit Luecken <= LUECKE_M bilden (senkrechte Kanten fuellen nie einen Lauf). Benachbarte Zeilen -> eine Kante. Form belegt: >= MIN_FOTOS Referenzfotos.
 2. AUSGESCHLOSSEN (andere Stufen bauen dort): Uhr (uhren_auto.json), Vorbauten (vorbauten_auto.json), Fenster-Ober/Unterkanten (Sohlbank, Sturz), Tor-/Bogenkasten
    (oeffnungen_auto.json), Traufe/Umgang (umgang_auto.json z0 bzw. Wandoberkante), Wandraender (Eckquader, Ortsteine).
 3. AUSLADUNG je Kante, zwei unabhaengige Fotomessungen:
    (a) KAPPA (wie sohlbank_aus_fotos): in jedem Einzelfoto-Ortho der Wand (<fein>/ortho_<fid>_einzeln, 1 cm) staerkster waagerechter Helligkeitssprung nahe der
        Kante (Zeilenprofil = Median ueber die Spalten der Kante, Teilpixel) -> z_obs; kappa = (z_obs - C_z) / (C_w - s); Y = C_z + kappa C_w = z + kappa d.
        Ausgleichsgerade ueber >= MIN_FOTOS Fotos mit Blickspanne >= K_SPANNE: Achsabschnitt = wahre Hoehe, Steigung = Ausladung d (Streuung per Bootstrap).
        Gilt, wenn Streuung <= 50 % |d| oder |d| < Druckmindestmass bei kleiner Streuung (= gemessen flach).
    (b) SWEEP: Median w_rel der Kantenpunkte (Dreieckspunkte aus >= 3 Fotos). Waagerechte Kanten sind bei waagerechter Basis tiefenschwach -> nur Ersatz.
    Ausladung = (a), sonst (b) wenn deutlich (q25 > 0 und Median >= Druckmindestmass). Gemessen flach (Farbkante: Putz/Stein, Bildrand) -> KEIN Bauteil.
    30.11.2026 DURCHGANG (Sued f01: gemalte Inschrift z 18,02 bekam kappa 0,16 m und wurde Partner der echten Kupferleiste 18,73 -> 1,2-m-Platte): je Foto der
    Anteil der 5-cm-Spaltenbloecke mit durchgehendem Sprung an z_obs (durchgang_im_foto); Median < DURCHGANG_MIN -> eine allein per kappa belegte Kante ist
    'unterbrochen' (Schrift/Bild/Steinkoepfe): kein Bauteil, kein Profilpartner, keine Uebertragung.
 4. BAUTEIL: vorstehende Kanten, die <= PAAR_MAX_M uebereinander liegen und sich in u ueberlappen, bilden EIN Profil (z, Ausladung je Kante); die naechste flache
    Kante darunter/darueber innerhalb 2 x Ausladung ist der Wandanschluss (Ausladung 0). Ohne Partnerkante: Hoehe = gemessene Ausladung (ANNAHME 45-Grad-Schraege,
    Herleitung im JSON). Typ: 'gesims' (Lauf >= GESIMS_ANTEIL der Wandbreite), 'verdachung' (kuerzer, Erkennerelement darunter), sonst 'band'.
    Ausladung unbestimmt, aber Form belegt -> NICHT gebaut, Grund in 'nicht_gebaut' + 'foto_auftrag' (nie erfinden). 06.12.2026 KET104, Nutzerregel: jede Seite
    nur aus ihren EIGENEN Fotos - die fruehere Uebertragung der Ausladung einer anderen Wand (gleiche Hoehe, ANNAHME) ist entfernt (unbestimmte_melden).
 5. BALKENKOEPFE: kompakte vorstehende Kantenhaufen (w_rel > 2 x Druckmindestmass, Breite <= KOPF_MAX_B, Hoehe <= KOPF_MAX_H, >= MIN_FOTOS) ausserhalb der
    Ausschlusszonen; REIHE = >= 2 gleich hohe, aehnlich grosse Haufen. Stueckzahl = Haufen, Teilung = Abstaende der u-Mitten, Groesse = Haufenausdehnung,
    Ausladung = (a) an Ober-/Unterkante, sonst (b).
 6. FEHLENDE_KANTEN_HAUFEN (kantenstufe.py, kanten_bericht.json): je Bauteil die Haufen in seiner Zone -> 'haufen' (Beleg, dass das Modell die Kante nicht hat).
 30.11.2026 BESTANDSSCHUTZ (Kette 1130b: Baender f00 z 2,7 / 9,3 und f01 z 16,1 des besten Stands 1129a fehlten; Tauschtest: gleicher Code, nur der Kanten-Sweep
 mit Stoermaske ~9 % duenner -> Kanten fielen aus der Rangfolge MAX_KANTEN bzw. lagen zu >= 50 % in der Vorbau-Zone): kanten_auswahl laesst eine Kante, die nur
 eine WEICHE Regel verwirft (Rangfolge, Ausschlusszone -> Teil ausserhalb als eigene Kante) und auf einem Linien-Bauteil von <objekt>/bestand/bauteile.json liegt,
 weiter durch Ausladung/Profil DIESES Laufs; Verwurf nur bei Rueckprojektion 'erfunden' am Bestand (tools/bestandsschutz.py, wie schlitze_wandbild).
 Test tests/test_linien_bestandsschutz.py.
 25.11.2026 (Kette 1122zd): ENDEN wandlanger Kanten (>= VERL_ANTEIL der Wand) aus den Einzelfoto-Orthos bis zur Wandkante verfolgt (linie_verlaengern); Uhr-Ausschluss
 als KREIS; Kopf-Ausladung = Median ALLER Haufenpunkte (nicht zirkulaer); kompakte freistehende Haufen ohne Tiefenschwelle -> Ausladung aus der PARALLAXE der
 Einzelfotos (ausladung_parallaxe; unsicher/ohne Abdeckung nur als Reihenpartner mit ANNAHME Nachbarmass); Wand mit < SWEEP_ANTEIL Kantenpunkten -> 'nicht_messbar'.
Ausgabe: audit/linien_auto.json {fassaden: {fid: {o, d, n, bauteile: [...], balkenkoepfe: [...], verworfen: [...]}}} -> bauteile.linien_aus_json (Generator);
 Bild audit/linien_auto.jpg (Wandbild mit Kanten: gruen gebaut, orange flach/Farbkante, grau ausgeschlossen, rot Balkenkoepfe; rechts w_rel ueber z).
Aufruf: linien_bauteile.py <objekt.json> <ebenen-ordner> <fassade-ordner> [--fein <fassade_fein>] [--kanten <kanten_bericht.json>] [--aus J] [--bild B] [--nur f01] [--bestand bauteile.json|''] [--rueckprojektion endmodell_tor.json]
rc 0 = mindestens ein Bauteil, 3 = nichts zu bauen (Bericht geschrieben), 1 = Eingaben fehlen.
Umgebung: /media/oem/scan/venv-seg/bin/python -I (numpy, scipy, cv2, matplotlib), CPU, < 1 GB RAM.
"""
import os as _os
if __name__ == "__main__": _os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")   # 07.12.2026 Laufzeit (wie uhr_variante/freiraum_tor): OpenBLAS-Faeden spinnen nach
#   jedem kleinen BLAS-Aufruf (stoer_im_ortho/sichtbar: (N,3)@(3,3)); Stand 20261207_103053 Wand 70,4 -> 60,0 s, CPU-user 504 -> 37 s, linien_auto.json + Bild bitgleich.
import sys, os, json, glob, argparse, time
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import gestalt_quelle as GQ   # gueltig(): Mehrheit der sehenden Fotos (06.12.2026, Balkenkopf-Haufen)
try: import bild_cache; bild_cache.installieren()   # 05.12.2026 LZ1: grosse Orthos nur einmal entkodieren (RCPARK_BILD_CACHE_MB=0 = aus)
except Exception as _e: print(f'WARNUNG bild_cache nicht installiert ({type(_e).__name__}: {str(_e)[:80]}) - Bilder werden jedes Mal neu gelesen', flush=True)

MIN_PUNKTE = 40; KOPF_Z_MIN = 2.5; Z_BIN = 0.05; U_ZELLE = 0.25; LUECKE_M = 0.5; RUN_MIN_M = 1.0; MIN_FOTOS = 3; MIN_PKT_ZELLE = 2
K_SPANNE = 0.1; MAX_AUSLADUNG = 1.0; PAAR_MAX_M = 0.8; GESIMS_ANTEIL = 0.7; RAND_M = 0.5
VERL_DURCHGANG = 0.75; VERL_ANTEIL = 0.5; SWEEP_ANTEIL = 0.1; VORBAU_UNTEN_M = 1.5; KOPF_MAX_B = 1.0; KOPF_MAX_H = 1.2; KOPF_DZ = 0.3; FENSTER_DZ = 0.25; MAX_KANTEN = 30


def druck_min():
    """Druckmindestmass in Gebaeude-Metern (MINMM x SCALE, wie bauteile.sohlbank) - kleinere Ausladung ist im Modell nicht darstellbar."""
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


# ------------------------------------------------------------------ Wandkoordinaten
def wand_rel(P, e):
    """Punkte P (N x 3, Modellrahmen) -> u, z, w_rel (Abstand vor der geneigten Wandebene der Ebene e aus ebenen.json)."""
    o, d, n = (np.asarray(e[k], float) for k in ("o", "d", "n"))
    u = (P[:, :2] - o) @ d; w = (P[:, :2] - o) @ n; z = P[:, 2]
    ne = e.get("neigung") or {}
    if "a" in ne: w0 = ne["a"] + ne.get("b_u", 0.0) * (u - ne.get("u_ref", 0.0)) + ne.get("c_z", 0.0) * (z - ne.get("z_ref", 0.0))
    else: w0 = float(e.get("w", 0.0))
    return u, z, w - w0


def ebene_w(e, u, z):
    """Lage der (geneigten) Wandebene bei (u, z), w ab o entlang n."""
    ne = e.get("neigung") or {}
    if "a" in ne: return float(ne["a"] + ne.get("b_u", 0.0) * (u - ne.get("u_ref", 0.0)) + ne.get("c_z", 0.0) * (z - ne.get("z_ref", 0.0)))
    return float(e.get("w", 0.0))


def in_wand(u, z, polys, rand=0.3):
    """Maske: (u, z) innerhalb eines Wandpolygons (fassaden.json polys_uz, um rand erweitert); ohne Polygone alles."""
    if not polys: return np.ones(len(u), bool)
    if isinstance(polys, str):
        try: polys = json.loads(polys)
        except Exception: return np.ones(len(u), bool)
    from matplotlib.path import Path
    m = np.zeros(len(u), bool); Q = np.column_stack([u, z])
    for pg in polys:
        if len(pg) >= 3: m |= Path(np.asarray(pg, float)).contains_points(Q, radius=rand) | Path(np.asarray(pg, float)[::-1]).contains_points(Q, radius=rand)
    return m


# ------------------------------------------------------------------ 1. waagerechte Kanten
def fotos_belegt(r, min_pkt=3):
    """Anzahl Referenzfotos, die eine Kante mit >= min_pkt Punkten tragen (kreuzende Fugenkanten liefern je Foto nur Einzelpunkte - Test 24.11.: eine Kante
    aus 2 Fotos zaehlte sonst 10 Fotos)."""
    _, c = np.unique(r, return_counts=True); return int((c >= min_pkt).sum())


def laeufe(zellen, luecke):
    """Sortierte belegte Zellindizes -> Liste (i0, i1) zusammenhaengender Laeufe (Luecke <= luecke Zellen)."""
    if len(zellen) == 0: return []
    L = []; a = b = zellen[0]
    for c in zellen[1:]:
        if c - b <= luecke + 1: b = c
        else: L.append((a, b)); a = b = c
    L.append((a, b)); return L


def kanten_finden(u, z, w, ref, zone, dw_max=0.07):
    """Waagerechte Kanten (Schritt 1). zone = (u0, u1, z0, z1) der Wand; Nachbarzeilen werden nur bei Tiefenunterschied <= dw_max (Druckmindestmass) vereint. Liefert Liste dict(z, u0, u1, punkte, fotos, w_med, w_q25, w_q75, idx)."""
    u0z, u1z = zone[0], zone[1]
    m = (u >= u0z - RAND_M) & (u <= u1z + RAND_M)
    iu = np.floor((u - u0z + RAND_M) / U_ZELLE).astype(int); iz = np.floor(z / Z_BIN).astype(int)
    zeilen = {}; reste = []
    for b in np.unique(iz[m]):
        mb = m & (iz == b); zc, cnt = np.unique(iu[mb], return_counts=True); zc = zc[cnt >= MIN_PKT_ZELLE]
        best = None; alle = []
        for a_, b_ in laeufe(list(zc), int(round(LUECKE_M / U_ZELLE))):
            lang = (b_ - a_ + 1) * U_ZELLE
            if lang >= RUN_MIN_M: alle.append((a_, b_, lang))
            if lang >= RUN_MIN_M and (best is None or lang > best[2]): best = alle[-1]
        if best:
            for r_ in alle:                                              # 18.12.2026: auch die NICHT laengsten Laeufe merken (Restlaeufe)
                ub_ = u0z - RAND_M + np.array([r_[0], r_[1] + 1]) * U_ZELLE; mm_ = mb & (u >= ub_[0]) & (u <= ub_[1])
                w_ = float(np.median(w[mm_]))
                if r_ is best: zeilen[int(b)] = best + (w_,)
                else: reste.append((int(b), r_[0], r_[1], r_[2], w_))
    roh = []; frei = sorted(zeilen); dw = dw_max; gruppen = []
    while frei:                                                          # benachbarte Zeilen mit ueberlappendem Lauf UND gleicher Tiefe -> eine Kante
        g = [frei.pop(0)]                                                # (Lauf 1122 f01: Verdachung = Wandanschluss 18,85 flach + Vorderkante 19,0-19,1 +0,08 m; zusammengelegt war sie 'unbestimmt')
        while (frei and frei[0] - g[-1] <= 2 and min(zeilen[frei[0]][1], zeilen[g[-1]][1]) >= max(zeilen[frei[0]][0], zeilen[g[-1]][0])
               and abs(zeilen[frei[0]][3] - zeilen[g[-1]][3]) <= dw): g.append(frei.pop(0))
        gruppen.append([(b, zeilen[b]) for b in g])
    # Restlaeufe (nicht der laengste Lauf ihres Bins): vorher still verworfen - ein Band, dessen Zellen im Bin durch eine > 0,5-m-Luecke getrennt waren, galt je nach
    # Gleichstand (4 gegen 5 Zellen) ganz oder nur als duenner Teil (Lauf 162119 f03: z 6,15-6,52 Band 1,15..5,15 / 1399 Punkte -> 1,15..2,9 / 84 Punkte).
    # Jetzt haengt sich ein Restlauf an GENAU EINE Hauptgruppe: die mit dem laengsten Ueberlapp (Nachbarbin <= 2, Ueberlapp, gleiche Tiefe). Er verbindet nie
    # zwei Hauptgruppen (Versuch 18.12.: Bruecken verschmolzen benachbarte Baender z 6,03/6,07/6,15 zu einer Kante) und schliesst nie eine Luecke ohne Lauf.
    # Ein Restlauf ohne Hauptgruppe bleibt verworfen. Ohne Restlauf bleibt alles bitgleich zum alten Weg.
    for (br, a1, b1_, l1, w1) in reste:
        best_g = None; best_o = 0.0
        for ig, gr in enumerate(gruppen):
            o = max((min(b1_, rr[1]) - max(a1, rr[0]) + 1 for bb, rr in gr if abs(bb - br) <= 2 and min(b1_, rr[1]) >= max(a1, rr[0]) and abs(w1 - rr[3]) <= dw), default=0)
            if o > best_o: best_g, best_o = ig, o
        if best_g is not None: gruppen[best_g].append((br, (a1, b1_, l1, w1)))
    for gr in sorted(gruppen, key=lambda gr: min(bb for bb, _ in gr)):
        bl = gr
        g = sorted({bb for bb, _ in bl}); a_ = min(rr[0] for _, rr in bl); b_ = max(rr[1] for _, rr in bl)
        ua, ub = u0z - RAND_M + a_ * U_ZELLE, u0z - RAND_M + (b_ + 1) * U_ZELLE
        idx = np.flatnonzero(m & np.isin(iz, g) & (u >= ua) & (u <= ub))
        if len(idx) < MIN_PUNKTE: continue
        ww = w[idx]
        roh.append(dict(z=round(float(np.mean(z[idx])), 3), u0=round(float(max(ua, u0z)), 2), u1=round(float(min(ub, u1z)), 2), punkte=int(len(idx)),
                        fotos=fotos_belegt(ref[idx]), w_med=round(float(np.median(ww)), 3), w_q25=round(float(np.percentile(ww, 25)), 3),
                        w_q75=round(float(np.percentile(ww, 75)), 3), idx=idx))
    return roh


# ------------------------------------------------------------------ 2. Ausschlusszonen
def ausschluss(fid, F_aud, zone, uhr_marge=0.3):
    """Rechtecke (u0, u1, z0, z1, grund) anderer Stufen auf Wand fid und z-Grenzen (z_min, z_max) fuer Linien-Bauteile.
    F_aud = dict(uhren, vorbauten, fenster, oeffnungen, umgang) (geladene Audit-JSON oder None)."""
    R = []
    U = (F_aud.get("uhren") or {}).get(fid) or {}
    for x in U.get("uhren", []):                                         # KREIS statt Quadrat (25.11. Kette 1122zd: die Balkenkoepfe Sued sitzen schraeg ueber der Uhr -
        r = 0.5 * float(x["d_aussen"]) + uhr_marge                       # in den Ecken des umschreibenden Quadrats, ausserhalb des Rings; das Quadrat schloss sie aus)
        R.append((x["u"] - r, x["u"] + r, x["z"] - r, x["z"] + r, "Uhr (uhren_auto)", dict(kreis=[float(x["u"]), float(x["z"]), r])))
    for Fv in (F_aud.get("vorbauten") or {}).get("fassaden", []):
        if Fv.get("id") != fid: continue
        for g in Fv.get("gruppen", []):
            if not g.get("verworfen"): R.append((g["u0"], g["u1"], g["z0"] - VORBAU_UNTEN_M, g["z1"] + 0.5, "Vorbau mit Konsolen darunter (vorbauten_auto)"))
    for q in ((F_aud.get("fenster") or {}).get(fid) or {}).get("fenster", []):
        # 05.12.2026 (Fleck auto12051442#1): Loch mit nur ANGENOMMENER Tiefe (dunkle Komponente, 'Sweep im Loch nicht messbar') ist kein Tiefenbeleg -
        # es sperrt die Kopfsuche nicht (in_zone koepfe=True); ein dort per Parallaxe belegter Kopf widerlegt das Loch (fenster_widerlegt)
        ann = str(q.get("tiefe_quelle") or "").startswith("ANNAHME")
        R.append((q["u0"] - 0.3, q["u1"] + 0.3, q["z0"] - FENSTER_DZ, q["z1"] + FENSTER_DZ, "Fenster mit Sohlbank/Sturz (fenster_auto, sohlbank_aus_fotos)",
                  dict(fenster={k: q[k] for k in ("u0", "u1", "z0", "z1")}, tiefe_unbelegt=ann)))
    for Fo in (F_aud.get("ortsteine") or {}).get("fassaden", []):
        if Fo.get("id") != fid: continue
        for k in Fo.get("kanten", []):
            # 06.12.2026 (KET101, Kopf f01 u 3,95 z 34,0 auf dem langen Eckquader): Steinbreiten (lang_m, steine[].b) misst ortsteine.py ab der FOTOKANTE der
            # Steine u_stein, nicht ab u_kante (Wandende aus der Ebene; f01 rechts 0,39 m weiter aussen) - ab u_kante endete die Sperre 0,39 m vor dem Zahnende.
            # Dazu je Lage das eigene Rechteck (lange Zaehne laenger als der Median lang_m). Test tools/test_ortstein_basis_stein.py
            try:
                uk = float(k["u_kante"]); us = float(k.get("u_stein", uk)); r_ = float(k.get("richtung", 1))
                a_, b_ = sorted((uk, us + r_ * float(k.get("lang_m") or 0.0)))
            except Exception: continue
            R.append((a_, b_, float(k["z0"]), float(k["z1"]), "Ortsteine (ortsteine_auto: Lagerfugen)"))
            for s in k.get("steine") or []:
                try: sa, sb = sorted((uk, us + r_ * float(s["b"])))
                except Exception: continue
                R.append((sa, sb, float(s["z0"]), float(s["z1"]), "Ortstein-Lage (ortsteine_auto: Steinbreite ab Fotokante)"))
    for q in ((F_aud.get("oeffnungen") or {}).get(fid) or {}).get("oeffnungen", []):
        k = q.get("kasten")
        if k: R.append((k[0], k[1], k[2], k[3] + 0.3, "Tor/Bogen (oeffnungen_auto)"))
    z_max = float(zone[3]) - 0.3
    ug = F_aud.get("umgang") or {}
    if ug.get("gefunden") and ug.get("z0") is not None: z_max = min(z_max, float(ug["z0"]) - 0.2)
    return R, 0.3, z_max


def in_zone(u0, u1, z, R, koepfe=False):
    """Grund, falls die Kante (u0..u1 bei z) zu >= 50 % in einem Ausschlussrechteck liegt, sonst None.
    koepfe=True (Balkenkopf-Suche): Rechtecke von Loechern ohne Tiefenmessung (tiefe_unbelegt) sperren nicht - die Parallaxe entscheidet (fenster_im_weg)."""
    for r_ in R:
        a, b, c, d_, g = r_[:5]
        if koepfe and (r_[5] if len(r_) > 5 and isinstance(r_[5], dict) else {}).get("tiefe_unbelegt"): continue
        kr = (r_[5] if len(r_) > 5 and isinstance(r_[5], dict) else {}).get("kreis")
        if kr:                                                           # Kreis (Uhr): Sehne bei Hoehe z statt umschreibendes Quadrat
            dz = z - kr[1]
            if abs(dz) >= kr[2]: continue
            h = float(np.sqrt(kr[2] ** 2 - dz * dz)); a, b = kr[0] - h, kr[0] + h
        elif not c <= z <= d_: continue
        ov = max(0.0, min(u1, b) - max(u0, a))
        if ov >= 0.5 * max(u1 - u0, 1e-6): return g
    return None


# ------------------------------------------------------------------ 3a. Ausladung gegen die Blickschraege (Einzelfoto-Orthos)
PUNKTE_CACHE = os.environ.get("RCPARK_LINIEN_PUNKTE_CACHE", "1") != "0"   # 07.12.2026 Laufzeit: Wandpunkte je Wand einmal statt je Foto (np.stack 12,6 s/127 Aufrufe)
_PUNKTE = {}


def _ortho_punkte(F, rast, W, i0, i1, versatz):
    """Wandpunkte (Welt) der Ortho-Zellen in Zeilen i0..i1 (Spalten 0..W-1) auf der Wandebene + versatz (bzw. Messflaeche mit Anzug) -> (P (N,3), ii-Gitter).
    Haengt nicht vom Foto ab -> mit PUNKTE_CACHE je Wand einmal (letzter Schluessel), dieselbe Rechnung wie bisher (bitgleich, test_linien_punkte_cache)."""
    key = (json.dumps([F.get(k) for k in ("o", "d", "n", "messflaeche")], sort_keys=True, default=str), tuple(rast), W, i0, i1, versatz)
    if PUNKTE_CACHE and key in _PUNKTE: return _PUNKTE[key]
    o, dd, n = (np.asarray(F[k], float) for k in ("o", "d", "n"))
    jj, ii = np.meshgrid(np.arange(W), np.arange(i0, i1)); u = rast[0] + (jj + 0.5) * rast[2]; z = rast[1] - (ii + 0.5) * rast[2]
    if (F.get("messflaeche") or {}).get("anzug"): versatz = __import__("wandbild_daten").messflaeche_w(F, z)       # 06.12.2026 ABW106: Messflaeche mit Anzug (je Zeile)
    P = np.stack([o[0] + u * dd[0] + versatz * n[0], o[1] + u * dd[1] + versatz * n[1], z], -1).reshape(-1, 3)
    if PUNKTE_CACHE: _PUNKTE.clear(); _PUNKTE[key] = (P, ii)
    return P, ii


def stoer_im_ortho(objekt, nm, F, rast, shape, i0, i1, versatz=0.0, ordner=None):
    """29.11.2026 (Nord f00 z 5,755: Weihnachtsbaum/Fahrleitung in den neuen 1129-Fotos machten kappa 0,75 m): Stoermaske (tools/stoer_sicht, Rohmaske im Rahmen
    des Originalfotos) ins Einzelortho dieser Wand bringen - Zellen der Zeilen i0..i1 auf der Wandebene (+ versatz) in die Kamera projizieren, Maske lesen.
    -> bool (H, W) True = Stoerer, oder None (keine Maske / keine Kamera / Schalter aus)."""
    import stoer_sicht as SS, fassade_ein_foto as FE
    if SS.modus() == "aus": return None
    d = ordner or SS.roh_ordner() or os.path.join(SS.CACHE, os.path.basename(os.path.dirname(os.path.abspath(objekt))), "roh")
    kf = os.path.join(os.path.dirname(os.path.abspath(objekt)), "messprotokoll", f"K-{nm}.json")
    if not os.path.isdir(d) or not os.path.exists(kf): return None
    try: K = FE.kamera(kf)
    except Exception: K = None
    if K is None: return None
    m = SS.roh_maske(d, nm, (int(round(2 * K["cy"])), int(round(2 * K["cx"]))))
    if m is None: return None
    H, W = shape[:2]; i0, i1 = max(0, i0), min(H, i1)
    P, ii = _ortho_punkte(F, rast, W, i0, i1, versatz)
    ok, mx, my, _ = FE.sichtbar(None, K, P, None)
    st = np.zeros(P.shape[0], bool); st[ok] = m[my[ok].astype(int), mx[ok].astype(int)]
    out = np.zeros((H, W), bool); out[i0:i1] = st.reshape(ii.shape); return out


def aufnahme_zeiten(objekt, namen, fotos_dir=None):
    """Aufnahmezeit (s, EXIF DateTimeOriginal, gps_unsicherheit.exif_zeit) je Fotoname aus fotos_dir bzw. objekt.json 'fotos_dir' (relativ zur Repo-Wurzel
    des Objekts oder dieses Werkzeugs). Fehlt das Foto oder die Zeit: None (Foto = eigene Sitzung). 06.12.2026, Sitzungsmodell der Kopf-Parallaxe."""
    from gps_unsicherheit import exif_zeit
    if fotos_dir is None:
        try: fd = json.load(open(objekt)).get("fotos_dir") or ""
        except Exception: fd = ""
        ka = [fd] if os.path.isabs(fd) else [os.path.join(r_, fd) for r_ in (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(objekt)))),
                                                                           os.path.dirname(os.path.dirname(os.path.abspath(__file__))))] if fd else []
        fotos_dir = next((k for k in ka if os.path.isdir(k)), None)
    Z = {}
    for nm in namen:
        pf = next(iter(sorted(glob.glob(os.path.join(fotos_dir, glob.escape(nm) + ".*")))), None) if fotos_dir else None
        Z[nm] = exif_zeit(pf) if pf else None
    return Z


def sonne_je_foto(objekt, namen, fotos_dir=None):
    """06.12.2026: Sonne je Foto fuer kopf_umriss -> {name: dict(v (Richtung zur Sonne, Modellrahmen) | None, licht 'sonne'|'nacht'|'ohne_zeit', zeit_quelle,
    sitzung)}. Lage aus objekt.json rahmen.mitte_utm (UTM 32, bilder_holen.utm_zu_wgs84) bzw. lage.lat/lon; Zeit aus EXIF DateTimeOriginal, Zone aus
    OffsetTimeOriginal, sonst ANNAHME Europe/Berlin (Vermerk zeit_quelle). Sonnenstand schatten.sonnenstand, Modellrahmen schatten.richtung_modell."""
    import datetime as dt_
    from zoneinfo import ZoneInfo
    import schatten as SCH
    try: O = json.load(open(objekt))
    except Exception: O = {}
    lage = O.get("lage") if isinstance(O.get("lage"), dict) and "lat" in O["lage"] else None
    if lage is None and (O.get("rahmen") or {}).get("mitte_utm"):
        from bilder_holen import utm_zu_wgs84
        la, lo = utm_zu_wgs84(*[float(x) for x in O["rahmen"]["mitte_utm"]]); lage = dict(lat=la, lon=lo, quelle="rahmen.mitte_utm (UTM 32)")
    if lage is None or not (O.get("rahmen") or {}).get("xhat_utm"): return {n: dict(v=None, licht="ohne_zeit", zeit_quelle="keine Lage/kein Rahmen") for n in namen}
    Oz = dict(O, lage=lage)
    if fotos_dir is None:
        fd = O.get("fotos_dir") or ""
        ka = [fd] if os.path.isabs(fd) else [os.path.join(r_, fd) for r_ in (os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(objekt)))),
                                                                           os.path.dirname(os.path.dirname(os.path.abspath(__file__))))] if fd else []
        fotos_dir = next((k for k in ka if os.path.isdir(k)), None)
    zt = aufnahme_zeiten(objekt, namen, fotos_dir); ses = sitzung_je_foto(list(namen), zt); out = {}
    for nm, sz in zip(namen, ses):
        pf = next(iter(sorted(glob.glob(os.path.join(fotos_dir, glob.escape(nm) + ".*")))), None) if fotos_dir else None
        t = oz = None
        if pf:
            try:
                from PIL import Image
                ex = Image.open(pf).getexif(); sub = ex.get_ifd(0x8769); t = sub.get(36867) or ex.get(306); oz = sub.get(36881) or sub.get(36880)
                t = dt_.datetime.strptime(str(t).strip()[:19], "%Y:%m:%d %H:%M:%S") if t else None
            except Exception: t = None
        if t is None: out[nm] = dict(v=None, licht="ohne_zeit", zeit_quelle="ohne EXIF-Zeit", sitzung=sz); continue
        tz, oz_ = SCH.exif_offset(oz)                                     # 17.12.2026: NUL-Fuellbytes der Handy-EXIF (vorher stilles ANNAHME)
        if tz is not None: zq = f"EXIF OffsetTime {oz_}"
        else: tz = ZoneInfo("Europe/Berlin"); zq = "ANNAHME Zeitzone Europe/Berlin (EXIF ohne lesbares OffsetTime)"
        utc = t.replace(tzinfo=tz).astimezone(dt_.timezone.utc); az, el = SCH.sonnenstand(utc, lage["lat"], lage["lon"])
        if el < UMRISS_EL_MIN: out[nm] = dict(v=None, licht="nacht", zeit_quelle=f"{t:%Y-%m-%d %H:%M} {zq}, Sonne {el:.0f} Grad", sitzung=sz); continue
        out[nm] = dict(v=SCH.richtung_modell(az, el, Oz), licht="sonne", zeit_quelle=f"{t:%Y-%m-%d %H:%M} {zq}, Sonne Az {az:.0f} H {el:.0f}", sitzung=sz)
    return out


def kamera_zentren(objekt, namen):
    """Kamerazentren (Modellrahmen) aus messprotokoll/K-<name>.json (wie sohlbank_aus_fotos)."""
    from sohlbank_aus_fotos import kamera_zentrum
    mp = os.path.join(os.path.dirname(os.path.abspath(objekt)), "messprotokoll"); C = {}
    for nm in namen:
        kf = os.path.join(mp, f"K-{nm}.json")
        if not os.path.exists(kf): continue
        try: K = json.load(open(kf)).get("kamera")
        except Exception: continue
        if isinstance(K, dict) and "rvec" in K: C[nm] = kamera_zentrum(K)
    return C


def kamera_hoehen(objekt, Z):
    """Kamerahoehe z (Modellrahmen) je Foto-Index des Sweeps (Z['fotos'], Index = ref); NaN ohne K-Datei, None ohne Fotoliste. 17.12.2026 P-W."""
    if "fotos" not in getattr(Z, "files", Z): return None
    nam = [os.path.splitext(str(x))[0] for x in Z["fotos"]]
    try: C = kamera_zentren(objekt, nam)
    except Exception as ex: print(f"  Kamerahoehen nicht lesbar ({ex}) - Sichtbarkeit von oben gilt als nicht belegt", flush=True); return None
    return np.array([float(C[n][2]) if n in C else np.nan for n in nam])


def kante_im_foto(g, rast, u0, u1, z, such=0.3):
    """Waagerechter Helligkeitssprung im Graubild g (Wandraster rast = (u0, z1, zelle), 0 = kein Foto) nahe Hoehe z ueber die Spalten u0..u1.
    Zeilenprofil = Median ueber die (je Spalte >= 90 % belegten) Spalten, >= 40 % der Spalten noetig. Unter den Spruengen >= 50 % des staerksten gilt der z
    naechste (zwei Kanten eines Gesimses liegen im Suchfenster). Teilpixel per Parabel. Liefert (z_obs, staerke, vorzeichen) oder None."""
    from scipy import ndimage as ndi
    ur, zr, c = rast; i0, i1 = int((zr - (z + such)) / c), int((zr - (z - such)) / c)
    j0, j1 = int((u0 - ur) / c), int((u1 - ur) / c); b = j1 - j0; j0, j1 = j0 + b // 10, j1 - b // 10
    i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, g.shape[0]), min(j1, g.shape[1])
    if i1 - i0 < 6 or j1 - j0 < 5: return None
    A = g[i0:i1, j0:j1].astype(np.float32); D = A > 0; sp = D.mean(0) >= 0.9
    if sp.mean() < 0.4: return None
    A = A[:, sp]; D = D[:, sp]
    A = ndi.gaussian_filter(np.where(D, A, np.median(A[D])), 1.0)
    p = np.median(A, axis=1)[::-1]; zz = (zr - (i0 + np.arange(i1 - i0) + 0.5) * c)[::-1]      # Index waechst mit z
    gr = np.abs(np.gradient(p)); ref = float(np.median(gr))
    pk = [i for i in range(1, len(gr) - 1) if gr[i] >= gr[i - 1] and gr[i] >= gr[i + 1] and gr[i] >= 0.5 * gr.max()]
    if not pk or gr.max() < 3.0 * max(ref, 0.5): return None             # kein deutlicher Sprung (Rauschen)
    i = min(pk, key=lambda k: abs(zz[k] - z)); s_ = float(np.sign(np.gradient(p)[i]))
    a_, b_, c_ = gr[i - 1], gr[i], gr[i + 1]; den = a_ - 2 * b_ + c_; di = 0.5 * (a_ - c_) / den if abs(den) > 1e-9 else 0.0
    return float(np.interp(i + np.clip(di, -0.5, 0.5), np.arange(len(zz)), zz)), float(gr[i]), s_


DURCHGANG_MIN = 0.5      # Anteil der 5-cm-Bloecke mit durchgehendem Sprung (Median ueber die Fotos); 30.11. gemessen: Schrift/Bild f01 0,38/0,43, echte Kanten 0,53-0,93
DURCHGANG_BLOCK = 0.05   # Blockbreite (m) fuer die Spaltenmittel des Sprungs


def durchgang_im_foto(g, rast, u0, u1, z_obs, dz=0.06):
    """30.11.2026 (Sued f01 'Verdachung' 1,2-m-Platte: kappa 0,16 m an der gemalten Inschrift 'Friburgi'/Heiligenschein z 18,02 - Zeilenmedian sieht einen
    Sprung, die Kante besteht aber nur aus Buchstaben/Bildteilen): Anteil der Spaltenbloecke (DURCHGANG_BLOCK) zwischen u0..u1 (Raender 10 %% weg), deren
    Helligkeit oberhalb/unterhalb z_obs (+- dz) mit dem Vorzeichen des Medians springt und mindestens 1/3 seines Betrags (>= 4 Grauwerte) erreicht.
    Gesims/Leiste/Schattenkante = durchgehend (~0,55-0,95), Schrift, Bild, Steinkoepfe = unterbrochen. -> float 0..1 oder None (zu wenig belegt)."""
    from scipy import ndimage as ndi
    ur, zr, c = rast; i = int((zr - z_obs) / c); k_ = max(2, int(round(dz / c)))
    j0, j1 = int((u0 - ur) / c), int((u1 - ur) / c); b = j1 - j0; j0, j1 = max(0, j0 + b // 10), min(g.shape[1], j1 - b // 10)
    if i - k_ < 0 or i + k_ + 1 > g.shape[0] or j1 - j0 < 5: return None
    A = g[i - k_:i + k_ + 1, j0:j1].astype(np.float32); D = (A > 0).all(0)
    if D.mean() < 0.4: return None
    A = ndi.gaussian_filter(A, 1.0)[:, D]; h = max(1, k_ // 2)
    gz = A[:h].mean(0) - A[-h:].mean(0)                                 # oben minus unten je Spalte
    nb = max(1, int(round(DURCHGANG_BLOCK / c))); n = len(gz) // nb
    if n < 3: return None
    B = gz[:n * nb].reshape(n, nb).mean(1); ref = abs(float(np.median(B)))
    return float(np.mean((np.sign(B) == np.sign(np.median(B))) & (np.abs(B) >= max(4.0, ref / 3.0))))


def flaeche_s(rel, rast, u0, u1, z, ersatz):
    """Lage der Ortho-Flaeche (relief_<fid>.png: (s + 10 m) in mm, 0 = keine) an der Kante - die Einzelfoto-Orthos liegen auf ihr (wie sohlbank_aus_fotos)."""
    if rel is None: return ersatz
    ur, zr, c = rast; i = int(round((zr - z) / c)); j0, j1 = max(0, int((u0 - ur) / c)), int((u1 - ur) / c)
    if not 0 <= i < rel.shape[0]: return ersatz
    R_ = rel[max(0, i - 3):i + 4, j0:j1]; R_ = R_[R_ > 0]
    return float(np.median(R_)) / 1000.0 - 10.0 if R_.size else ersatz


def ausladung_kappa(fotos, rast, kanten, F, versatz, rel=None):
    """(a) je Kante: Gerade Y = z + kappa d ueber die Einzelfotos (sohlbank_aus_fotos.gerade). fotos = [(name, g, C)].
    Ergebnis wird in die Kanten geschrieben: kappa = dict(d, streuung, z, fotos, spanne) oder dict(fehler)."""
    from sohlbank_aus_fotos import gerade
    o, d, n = (np.asarray(F[k], float) for k in ("o", "d", "n"))
    for K in kanten:
        X, Y, DG = [], [], []; s_ = flaeche_s(rel, rast, K["u0"], K["u1"], K["z"], versatz); K["ortho_s"] = round(s_, 3)
        for nm, g, C in fotos:
            Cu, Cw, Cz = float((C[:2] - o) @ d), float((C[:2] - o) @ n) - s_, float(C[2])
            if Cw < 2.0: continue
            r = kante_im_foto(g, rast, K["u0"], K["u1"], K["z"])
            if r is None: continue
            ka = (r[0] - Cz) / Cw; X.append(ka); Y.append(Cz + ka * Cw)
            dg = durchgang_im_foto(g, rast, K["u0"], K["u1"], r[0])
            if dg is not None: DG.append(dg)
        if len(DG) >= MIN_FOTOS: K["durchgang"] = round(float(np.median(DG)), 3); K["durchgang_fotos"] = len(DG)
        sp = float(np.ptp(X)) if X else 0.0
        if len(X) < MIN_FOTOS or sp < K_SPANNE:
            K["kappa"] = dict(fehler=f"{len(X)} Fotos mit Kante, Blickspanne {sp:.2f} (noetig >= {MIN_FOTOS} / {K_SPANNE})"); continue
        f = gerade(X, Y, MIN_FOTOS)
        if f is None or f["streuung_d"] is None: K["kappa"] = dict(fehler="Ausgleich nicht bestimmt", fotos=len(X)); continue
        res_ = np.asarray(Y) - (f["a"] + f["d"] * np.asarray(X)); mad_ = float(np.median(np.abs(res_ - np.median(res_))))
        if mad_ > KAPPA_RESID_MAX:
            # 29.11.2026 Nord f00 z 5,755: die Fotos sahen ZWEI Lagerfugen (z_beob 5,50-5,53 bzw. 5,97-6,01), nahe Fotos die obere, ferne meist die untere ->
            # Scheinsteigung d 0,742. Stoermaske aendert nichts (0 % Stoerer im Band). Kantenhoehen je Foto uneinig = keine Kante, kein kappa.
            K["kappa"] = dict(fehler=f"Kantenhoehe je Foto uneinig (Residuen-MAD {mad_:.3f} m > {KAPPA_RESID_MAX}, z_beob {min(Y):.2f}..{max(Y):.2f}) - Kante springt zwischen Fugen", fotos=len(X), d_verworfen=round(f["d"], 3)); continue
        K["kappa"] = dict(d=round(f["d"], 3), streuung=round(f["streuung_d"], 3), z=round(f["a"], 3), fotos=int(f["n"]), spanne=round(sp, 3), resid_mad=round(mad_, 3))
    kappa_nachbar_pruefen(kanten)


def kappa_nachbar_pruefen(kanten, toleranz=Z_BIN):
    """01.12.2026 (TOR45, Kette 1201c Nord f00): kante_im_foto sucht +-0,3 m um die Kante und nimmt den naechsten STARKEN Sprung - ist die eigene Kante schwach
    (Phantom im Sweep: Eckquaderkoepfe ueber dem Gesims, glatter Putz), findet sie die starke NACHBARKANTE. Die kappa-Gerade liefert deren Hoehe (Achsenabschnitt
    a = Kantenhoehe auf der Wand): Kante z 27,907 -> kappa z 27,683 = Gesimskante z 27,695 (deren eigenes kappa 27,684). Ihr d (0,141) wurde als Ausladung
    der Phantomkante gebaut -> Gesims 27,695..27,977 im Putz statt am Band 27,5..27,7. Regel (ohne neue Schwelle): liegt der kappa-Achsenabschnitt weiter als
    eine Sweep-Hoehenzeile (Z_BIN) von der eigenen Kante und NAEHER an einer anderen Kante derselben Wand (u-Ueberlappung), gehoert der Beleg der Nachbarkante ->
    kappa dieser Kante = fehler (kein Beleg), die Kante bleibt beim Sweep-Urteil (ausladung_entscheiden)."""
    for K in kanten:
        kp = K.get("kappa") or {}
        if "z" not in kp or "d" not in kp: continue
        a, eigen = float(kp["z"]), abs(float(kp["z"]) - float(K["z"]))
        if eigen <= toleranz: continue
        nb = [x for x in kanten if x is not K and ueberlapp(K, x)]
        if not nb: continue
        n_ = min(nb, key=lambda x: abs(float(x["z"]) - a))
        if abs(float(n_["z"]) - a) < eigen:
            K["kappa"] = dict(fehler=f"kappa misst die Nachbarkante z {float(n_['z']):.3f} (Parallaxe-Hoehe {a:.3f}, eigene Kante {float(K['z']):.3f}) - kein Beleg dieser Kante",
                              fotos=kp.get("fotos"), z_fremd=round(a, 3), d_verworfen=kp.get("d"),
                              fremd={x: kp[x] for x in ("d", "streuung", "fotos", "spanne", "resid_mad") if x in kp})   # 07.12. TOR127: sweep_gegen_kappa


NCC_LOG = []             # (schwelle, annahme) je Parallaxe-Messung dieses Laufs
MIN_NCC = 0.5            # FALLBACK (ANNAHME) der Normkorrelation; Standard: ncc_nullschwelle() aus der Nullkontrolle je Kopf (25.11., tools/schwellen_beleg.py)


def ncc_nullschwelle(null_mx, q=0.95, min_n=3):
    """NULLKONTROLLE der Vorlagensuche (25.11.2026): dieselbe Vorlage in einem Suchfenster gleicher Groesse, senkrecht um Kopfhoehe + 2 x (Rand + Suche) versetzt
    (Wand neben der Kopfreihe - dort ist der Kopf nicht). Was die Vorlage dort an Korrelation findet, ist Zufall/Wandtextur -> Schwelle = q-Quantil dieser
    Null-Maxima ueber die Fotos. -> (schwelle, quelle) bzw. (None, grund) bei < min_n Null-Werten (Aufrufer: MIN_NCC als ANNAHME)."""
    v = np.asarray([x for x in null_mx if x is not None and np.isfinite(x)], float)
    if len(v) < min_n: return None, f"nur {len(v)} Null-Fenster (< {min_n})"
    return float(np.quantile(v, q)), f"Nullkontrolle {q:.0%}-Quantil der Korrelation im versetzten Fenster ({len(v)} Fotos, Median {np.median(v):.2f})"


def ausladung_parallaxe(fotos, rast, F, s_, box, rand=0.1, such=0.45, min_ncc=None, s_belegt=0.75, zeiten=None):
    """(c) Ausladung eines kompakten Bauteils (Balkenkopf) aus dem VERSATZ in den Einzelfoto-Orthos (25.11.2026). Ein Punkt d vor der Ortho-Flaeche s erscheint im
    Ortho eines Fotos mit Zentrum C um d * (p - C_uz) / (C_w - s - d) verschoben; Wandpunkte (d = 0) stehen still. Vorlage = Ausschnitt (box + rand) aus dem
    FRONTALSTEN Foto, Suche per Normkorrelation (cv2) in jedem anderen Foto (+- such m); je Foto d_i = (delta . da) / |da|^2 (da = a_i - a_ref, a = (p - C)/(C_w - s)),
    d = Median, Streuung = Bootstrap des Medians. fotos = [(name, g, C)] mit VOLLEN Graubildern. Liefert dict(d, streuung, fotos, spanne) bzw. None."""
    import cv2
    o, dd, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); ur, zr, c = rast
    u0, u1, z0, z1 = box; pu, pz = 0.5 * (u0 + u1), 0.5 * (z0 + z1)
    pix = lambda u_, z_: (int(round((u_ - ur) / c)), int(round((zr - z_) / c)))
    tj0, ti0 = pix(u0 - rand, z1 + rand); tj1, ti1 = pix(u1 + rand, z0 - rand)
    sj0, si0 = pix(u0 - rand - such, z1 + rand + such); sj1, si1 = pix(u1 + rand + such, z0 - rand - such)
    kand = []
    for nm, g, C in fotos:
        if si0 < 0 or sj0 < 0 or si1 > g.shape[0] or sj1 > g.shape[1]: continue
        Cw = float((C[:2] - o) @ n) - s_
        if Cw < 2.0: continue
        T = g[ti0:ti1, tj0:tj1]
        if T.size == 0 or (T > 0).mean() < 0.95 or (g[si0:si1, sj0:sj1] > 0).mean() < s_belegt: continue
        a = np.array([(pu - float((C[:2] - o) @ dd)) / Cw, (pz - float(C[2])) / Cw]); kand.append((nm, g, a, np.asarray(C, float)))
    if len(kand) < MIN_FOTOS:
        if such > SUCH_KLEIN: return ausladung_parallaxe(fotos, rast, F, s_, box, rand=rand, such=SUCH_KLEIN, min_ncc=min_ncc, s_belegt=s_belegt, zeiten=zeiten)   # 30.11. Befund 12
        return None
    k0, vorlage_wahl = vorlage_medoid(kand, (ti0, ti1, tj0, tj1), (si0, si1, sj0, sj1))   # 06.12.2026: Beleuchtungs-Mehrheit statt frontalstes Foto
    T = kand[k0][1][ti0:ti1, tj0:tj1].astype(np.float32)
    if float(T.std()) < 3.0: return None                                 # keine Struktur in der Vorlage
    if min_ncc is None and os.environ.get("NCC_FEST") != "1":                # Schwelle aus der Nullkontrolle (versetztes Fenster derselben Fotos)
        dzi = (si1 - si0); nul = []
        for k, (nm, g, a, _C) in enumerate(kand):
            if k == k0: continue
            for sh in (-dzi, dzi):
                a0, a1 = si0 + sh, si1 + sh
                if a0 < 0 or a1 > g.shape[0]: continue
                Sn = g[a0:a1, sj0:sj1]
                if (Sn > 0).mean() < s_belegt: continue
                nul.append(float(cv2.minMaxLoc(cv2.matchTemplate(Sn.astype(np.float32), T, cv2.TM_CCOEFF_NORMED))[1])); break
        thr_, ncc_q = ncc_nullschwelle(nul)
        ncc_annahme = None if thr_ is not None else ncc_q; thr_ = MIN_NCC if thr_ is None else thr_
    else: thr_, ncc_q, ncc_annahme = (MIN_NCC if min_ncc is None else float(min_ncc)), "vorgegeben", ("NCC_FEST=1 (Vergleichslauf)" if min_ncc is None else None)
    # 06.12.2026 (Fleck auto12051442#1, f00-Konsolen d -0,35/-0,48): Versatz je Foto GEGEN DEN WANDRING um den Kopf (Kopf ausgeblendet) - ein Registrierversatz
    # des ganzen Einzelorthos verschiebt Wand und Kopf gleich und faellt heraus; Ausladung dann gegen die in den Fotos sichtbare Wand (bezug 'wandring').
    # Ringvorlage ohne Struktur (glatter Putz) oder < MIN_FOTOS gueltige Ringtreffer -> wie bisher gegen die Ortho-Flaeche (bezug 'ortho').
    (wi0, wi1, wj0, wj1) = (ti0 - int(round(RING_M / c)), ti1 + int(round(RING_M / c)), tj0 - int(round(RING_M / c)), tj1 + int(round(RING_M / c)))
    sw = int(round(such / c)); ring = None
    if wi0 - sw >= 0 and wj0 - sw >= 0:
        Wt = kand[k0][1][wi0:wi1, wj0:wj1].astype(np.float32)
        if Wt.shape == (wi1 - wi0, wj1 - wj0):
            Wm = (Wt > 0).astype(np.float32); Wm[ti0 - wi0:ti1 - wi0, tj0 - wj0:tj1 - wj0] = 0
            from scipy import ndimage as ndi_                             # 06.12.2026 (test_kopf_umriss Probe 5): dunkle Huelle des Kopfes (Seitenflaeche, Schlagschatten)
            dk_ = (Wt > 0) & (Wt < 0.85 * float(np.median(Wt[Wt > 0])))        # reicht ueber den Kasten in den Ring und wandert mit Kopf/Sonne -> nicht als Wand werten
            lb_, _ = ndi_.label(dk_); ids_ = np.unique(lb_[ti0 - wi0:ti1 - wi0, tj0 - wj0:tj1 - wj0]); ids_ = ids_[ids_ > 0]
            if len(ids_): Wm[ndi_.binary_dilation(np.isin(lb_, ids_), iterations=5)] = 0
            if Wm.mean() >= 0.5 and float(Wt[Wm > 0].std()) >= RING_STD: ring = (Wt, Wm)
    ring_dw = {}
    if ring is not None:
        for k, (nm, g, a, _C) in enumerate(kand):
            if k == k0 or wi1 + sw > g.shape[0] or wj1 + sw > g.shape[1]: continue
            Vs = g[wi0 - sw:wi1 + sw, wj0 - sw:wj1 + sw].astype(np.float32)
            if (Vs > 0).mean() < s_belegt: continue
            Rw = cv2.matchTemplate(Vs, ring[0], cv2.TM_CCOEFF_NORMED, mask=ring[1]); Rw[~np.isfinite(Rw)] = -1; _, mw, _, lw = cv2.minMaxLoc(Rw)
            if mw < max(thr_, RING_NCC) or lw[0] in (0, Rw.shape[1] - 1) or lw[1] in (0, Rw.shape[0] - 1): continue   # schwach oder am Suchrand = kein Treffer
            ring_dw[k] = np.array([(lw[0] - sw) * c, -(lw[1] - sw) * c])
    bezug = "wandring" if len(ring_dw) + 1 >= MIN_FOTOS else "ortho"
    di, da_, Cs_, dv, av, nm_ = [], [], [], [], [], []
    for k, (nm, g, a, Ck) in enumerate(kand):
        if k == k0 or (bezug == "wandring" and k not in ring_dw): continue
        S = g[si0:si1, sj0:sj1].astype(np.float32); Rm = cv2.matchTemplate(S, T, cv2.TM_CCOEFF_NORMED); _, mx, _, loc = cv2.minMaxLoc(Rm)
        if mx < thr_: continue
        delta = np.array([(loc[0] + sj0 - tj0) * c, -(loc[1] + si0 - ti0) * c]); da = a - kand[k0][2]; nn = float(da @ da)
        if nn < 0.05 ** 2: continue
        if bezug == "wandring": delta = delta - ring_dw[k]
        di.append(float(delta @ da) / nn); da_.append(float(np.sqrt(nn))); Cs_.append(Ck); dv.append(delta); av.append(da); nm_.append(nm)
    if len(di) + 1 < MIN_FOTOS: return None
    if min_ncc is None and not ncc_annahme and len(di) < 0.5 * len(kand[:-1] or [0]):     # Vorlage nicht unterscheidbar: in der Mehrheit der Fotos schlaegt der Treffer die Nullkontrolle nicht
        return None                                                      # (1122 f03 z 15,5: Null-Median 0,95 - senkrechter Streifen, z-Versatz unbestimmt)
    # 06.12.2026: Serie vom selben Standpunkt = EIN Blick (f00: 5 von 10 Fotos IMG_20261106_113015-113029); mit Aufnahmezeiten: Sitzung = gleiches Licht
    # (Schlagschatten/Flutlicht verschieben den dunklen Fleck je Sitzung konstant) -> Versatz je Sitzung frei, nur Blickunterschiede INNERHALB einer Sitzung
    # tragen d. Die Vorlage zaehlt dann als Punkt (Versatz 0) ihrer Sitzung. Ohne Zeiten: eine Sitzung, Vorlagen-Fehler als gemeinsamer Versatz.
    if zeiten is not None:
        ses = sitzung_je_foto([kand[k0][0]] + nm_, zeiten); sv = ses[1:]
        dv = [np.zeros(2)] + dv; av = [np.zeros(2)] + av; Cs_ = [kand[k0][3]] + Cs_; sv = [ses[0]] + sv
    else: sv = [0] * len(dv)
    G = standpunkt_gruppen(dv, av, Cs_, sitzung=sv)
    d, se, t_ = parallaxe_fit(G)
    n_info = sum(1 for g in G if sum(1 for h in G if h[2] == g[2]) >= 2) if zeiten is not None else len(G)
    if n_info < MIN_FOTOS: return None                                   # >= 3 Standpunkte, die d tragen (ohne Zeiten: ausser der Vorlage)
    if not np.isfinite(d) or not np.isfinite(se): return None
    rng = np.random.default_rng(0); bs = [parallaxe_fit([G[i] for i in rng.integers(0, len(G), len(G))])[0] for _ in range(200)]   # Bootstrap ueber Standpunkte
    bs = [x for x in bs if np.isfinite(x)]
    return dict(d=round(float(d), 3), streuung=round(float(max(np.std(bs) if len(bs) >= 20 else se, se)), 3), vorlage_versatz=None if t_ is None else [round(float(x), 3) for x in t_], fotos=len(di) + 1, standpunkte=n_info + (0 if zeiten is not None else 1),
                sitzungen=len({g[2] for g in G if sum(1 for h in G if h[2] == g[2]) >= 2}), spanne=round(float(max(da_)), 3),
                vorlage=kand[k0][0], vorlage_wahl=vorlage_wahl, bezug=bezug, ring_fotos=len(ring_dw),
                ncc_schwelle=round(float(thr_), 3), ncc_quelle=ncc_q, ncc_annahme=ncc_annahme)


def standpunkt_gruppen(dv, av, Cs, r=None, sitzung=None):
    """Fotos derselben Sitzung, deren Kamerazentren < r (STANDPUNKT_M) auseinander liegen (Serie vom selben Standpunkt), zaehlen als EIN Blick
    -> [(Versatz-Median, Blickdifferenz-Mittel, Sitzung)]."""
    r = STANDPUNKT_M if r is None else r; gr = []; sitzung = [0] * len(dv) if sitzung is None else sitzung
    for d_, a_, C, sz in zip(dv, av, Cs, sitzung):
        for g_ in gr:
            if g_[3] == sz and float(np.linalg.norm(np.asarray(C, float) - g_[0])) < r: g_[1].append(d_); g_[2].append(a_); break
        else: gr.append((np.asarray(C, float), [d_], [a_], sz))
    return [(np.median(np.asarray(v), axis=0), np.mean(np.asarray(w), axis=0), sz) for _, v, w, sz in gr]


def sitzung_je_foto(namen, zeiten, luecke_s=None):
    """Aufnahmesitzung je Foto (gleiches Licht): Zeiten (s, aus EXIF) mit Luecke <= luecke_s (gps_unsicherheit.SITZUNG_LUECKE_S) = eine Sitzung;
    Foto OHNE Zeit = eigene Sitzung (Licht unbekannt, traegt keine Parallaxe)."""
    from gps_unsicherheit import SITZUNG_LUECKE_S
    lu = SITZUNG_LUECKE_S if luecke_s is None else luecke_s; out = []; ix = []
    for i, n in enumerate(namen):
        t = zeiten.get(n)
        if t is None or not np.isfinite(t): out.append(f"ohne_zeit:{n}"); continue
        out.append(None); ix.append((float(t), i))
    k = -1; letzte = None
    for t, i in sorted(ix):
        if letzte is None or t - letzte > lu: k += 1
        out[i] = k; letzte = t
    return out


def parallaxe_fit(G, c_min=0.02):
    """Ausladung d aus Versatz_i = t_Sitzung + d * Blickdifferenz_i ueber die Standpunkte G = [(Versatz, Blickdifferenz, Sitzung)]. t = gemeinsamer Fehler
    je Sitzung (Vorlage, Beleuchtung/Schlagschatten, Registrierung - 06.12.2026: Nachtfoto/Sonnenstand verschoben den dunklen Fleck konstant), d = Steigung.
    Nur Sitzungen mit >= 2 Standpunkten tragen d. Ausgleich in u und z gemeinsam, robust (Tukey, Massstab = MAD der Reste, mind. c_min = 2 Pixel);
    Standpunkte mit kleiner Blickdifferenz zaehlen wenig (der Quotient je Foto verstaerkte dort das Rauschen). -> (d, Standardfehler, t der groessten Sitzung)."""
    nan = (float("nan"), float("inf"), None)
    sk = [g[2] for g in G]; info = [s for s in dict.fromkeys(sk) if sk.count(s) >= 2]
    G = [g for g in G if g[2] in info]; n = len(G)
    if n < 3: return nan
    D = np.asarray([g[0] for g in G], float).reshape(-1, 2); A = np.asarray([g[1] for g in G], float).reshape(-1, 2); si = [info.index(g[2]) for g in G]
    X = np.zeros((2 * n, 2 * len(info) + 1)); y = D.reshape(-1)
    for i, k in enumerate(si): X[2 * i, 2 * k] = 1; X[2 * i + 1, 2 * k + 1] = 1; X[2 * i, -1] = A[i, 0]; X[2 * i + 1, -1] = A[i, 1]
    if np.linalg.matrix_rank(X) < X.shape[1] or 2 * n - X.shape[1] < 1: return nan
    w = np.ones(n)
    for _ in range(15):
        W = np.repeat(w, 2); b_ = np.linalg.lstsq(X * W[:, None], y * W, rcond=None)[0]
        R = np.linalg.norm((y - X @ b_).reshape(-1, 2), axis=1); s_ = max(1.4826 * float(np.median(R)), c_min)
        w_neu = np.where(R < 4.685 * s_, (1 - (R / (4.685 * s_)) ** 2) ** 2, 0.0)
        m_ = np.repeat(w_neu > 0, 2)
        if np.linalg.matrix_rank(X[m_]) < X.shape[1] or m_.sum() - X.shape[1] < 1: break
        w = w_neu
    m = np.repeat(w > 0, 2); Xm, ym = X[m], y[m]
    keep = np.abs(Xm).sum(0) > 0; Xm = Xm[:, keep]
    if len(ym) - Xm.shape[1] < 1 or np.linalg.matrix_rank(Xm) < Xm.shape[1]: return nan
    b_ = np.linalg.lstsq(Xm, ym, rcond=None)[0]; r = ym - Xm @ b_
    s2 = max(float(r @ r) / (len(ym) - Xm.shape[1]), c_min ** 2 / 4)          # Rest nie unter 1 Pixel (sonst Scheingenauigkeit bei wenigen Freiheitsgraden)
    cov = s2 * np.linalg.pinv(Xm.T @ Xm)
    gross = max(range(len(info)), key=lambda k: si.count(k)); t_ = b_[[int(x) for x in np.cumsum(keep)[[2 * gross, 2 * gross + 1]] - 1]] if keep[2 * gross] and keep[2 * gross + 1] else None
    return float(b_[-1]), float(np.sqrt(max(cov[-1, -1], 0.0))), t_


UMRISS_Q = tuple(round(0.45 + 0.05 * i, 2) for i in range(9))   # Schwellenband (Anteil der Wandhelligkeit) fuer den dunklen Umriss (06.12.2026)
UMRISS_PLATEAU_N = 3     # mindestens so viele aufeinanderfolgende Schwellen mit Spanne(d) < Druckmass
UMRISS_E_SPANNE = 0.2    # ANNAHME: Ausdehnungen E (Blick/Sonne) der Fotos muessen sich um >= 0,2 unterscheiden (sonst d nicht trennbar von b0/h0)
UMRISS_EL_MIN = 3.0      # Sonnenhoehe (Grad) darunter: Daemmerung/Nacht/Kunstlicht -> Foto nicht im Ausgleich


def _spannweite(a_, k_):
    """Ausdehnung des dunklen Umrisses je Achse (Vielfaches von d): Spannweite von {0 (Fuss an der Wand), a (Stirn im Ortho), -k (Schattenrand auf der Wand)}."""
    w = [0.0, float(a_)] + ([] if k_ is None else [-float(k_)])
    return max(w) - min(w)


UMRISS_ABDECKUNG_MIN = 0.95   # Anteil belegter Pixel im Umriss-Fenster (Kasten + Raender), darunter kein Umriss (Teilabdeckung schneidet den Umriss ab).
                              # 17.12.2026 gemessen (f03 Kasten z 34, 37 Einzelorthos): 95/80/60 % -> 1/1/2 Standpunkte mit Licht - Senken bringt keine 3; Schwelle bleibt.


def umriss_fenster(g, rast, box, rand_u=0.8, rand_oben=0.5, rand_unten=1.2):
    """Umriss-Fenster (Kasten + Raender) im Einzelortho g -> (Ausschnitt float32, i0, j0, Anteil belegter Pixel) bzw. (None, i0, j0, Anteil) wenn das Fenster
    das Raster verlaesst (Anteil dann ueber den Teil im Raster, bezogen auf das ganze Fenster)."""
    ur, zr, c = rast; u0, u1, z0, z1 = box
    j0, j1 = int((u0 - rand_u - ur) / c), int((u1 + rand_u - ur) / c); i0, i1 = int((zr - (z1 + rand_oben)) / c), int((zr - (z0 - rand_unten)) / c)
    n = max((i1 - i0) * (j1 - j0), 1); T = g[max(i0, 0):max(i1, 0), max(j0, 0):max(j1, 0)]; anteil = float((T > 0).sum()) / n
    if j0 < 0 or i0 < 0 or j1 > g.shape[1] or i1 > g.shape[0]: return None, i0, j0, anteil
    return g[i0:i1, j0:j1].astype(np.float32), i0, j0, anteil


def umriss_im_foto(g, rast, box, q, rand_u=0.8, rand_oben=0.5, rand_unten=1.2):
    """Dunkler Umriss (< q * Wandhelligkeit) um den Kopf im Einzelortho g: Komponente naechst der Kastenmitte -> (Breite, Hoehe, u_lo, u_hi, z_lo, z_hi) in m bzw. None
    (keine Komponente, Rand beruehrt, Foto deckt nicht). Wandhelligkeit = Median ausserhalb des um 0,2 m erweiterten Kastens."""
    from scipy import ndimage as ndi
    import cv2
    ur, zr, c = rast; u0, u1, z0, z1 = box
    A, i0, j0, anteil = umriss_fenster(g, rast, box, rand_u, rand_oben, rand_unten)
    if A is None or anteil < UMRISS_ABDECKUNG_MIN: return None
    bj0, bj1 = int((u0 - 0.2 - ur) / c) - j0, int((u1 + 0.2 - ur) / c) - j0; bi0, bi1 = int((zr - (z1 + 0.2)) / c) - i0, int((zr - (z0 - 0.2)) / c) - i0
    aus = np.ones(A.shape, bool); aus[max(bi0, 0):bi1, max(bj0, 0):bj1] = False; aus &= A > 0
    wand = float(np.median(A[aus])) if aus.any() else 0.0
    if wand <= 0: return None
    M = cv2.GaussianBlur(A, (0, 0), 1.5) < q * wand; M = ndi.binary_opening(M, iterations=2); lab, n = ndi.label(M)
    if n == 0: return None
    ci, cj = 0.5 * (bi0 + bi1), 0.5 * (bj0 + bj1); best, bd = None, 1e9
    for k, sl in enumerate(ndi.find_objects(lab), 1):
        ii, jj = np.nonzero(lab[sl] == k); ii = ii + sl[0].start; jj = jj + sl[1].start
        dd = float(np.min(np.hypot(ii - ci, jj - cj)))
        if dd < bd: bd, best = dd, (ii.min(), ii.max(), jj.min(), jj.max())
    if best is None or bd * c > 0.3: return None                       # kein dunkler Umriss am Kasten
    a0, a1, b0_, b1_ = best
    if a0 == 0 or b0_ == 0 or a1 == A.shape[0] - 1 or b1_ == A.shape[1] - 1: return None   # Umriss laeuft aus dem Fenster (Schatten/Struktur unbegrenzt)
    return (b1_ - b0_ + 1) * c, (a1 - a0 + 1) * c, ur + (j0 + b0_) * c, ur + (j0 + b1_ + 1) * c, zr - (i0 + a1 + 1) * c, zr - (i0 + a0) * c


def schatten_unvollstaendig(m, top, k, dmin):
    """07.12.2026 (Sued rechts f01, ov_0044: langer HELLGRAUER Schlagschatten ~0,65-0,7 der Wand faellt bei tiefen Schwellen aus der Maske -> 'zwei Plateaus'):
    Umriss m bei Schwelle q gegen den Umriss top am oberen Bandende. Fehlt m nur auf den Seiten, auf die der Schlagschatten faellt (-k), um >= Druckmass,
    ist die Schattenflaeche bei q nicht vollstaendig erfasst -> True (Foto bei q nicht im Ausgleich). Fehlt es (auch) auf anderen Seiten: kein Schatteneffekt -> False."""
    if m is None or top is None or len(m) < 6 or len(top) < 6 or k is None: return False
    fehl = dict(ulo=m[2] - top[2], uhi=top[3] - m[3], zlo=m[4] - top[4], zhi=top[5] - m[5])
    seite = dict(ulo=-k[0] < -0.05, uhi=-k[0] > 0.05, zlo=-k[1] < -0.05, zhi=-k[1] > 0.05)
    gross = [e for e, v in fehl.items() if v >= dmin]
    return bool(gross) and all(seite[e] for e in gross)


def _umriss_fit(Z, c_min=0.01):
    """Z = [(breite, hoehe, E_u, E_z)] -> (d, Standardfehler, Rest-RMS, n_gewertet) robust (Tukey) aus breite = b0 + d E_u, hoehe = h0 + d E_z, bzw. Nones."""
    n = len(Z); leer = (None, None, None, 0)
    if n < 3: return leer
    X = np.zeros((2 * n, 3)); y = np.zeros(2 * n)
    for i, (b, h, eu, ez) in enumerate(Z): X[2 * i] = (1, 0, eu); X[2 * i + 1] = (0, 1, ez); y[2 * i] = b; y[2 * i + 1] = h
    if np.linalg.matrix_rank(X) < 3: return leer
    w = np.ones(n)
    for _ in range(10):
        W = np.repeat(w, 2); bb = np.linalg.lstsq(X * W[:, None], y * W, rcond=None)[0]
        R = np.linalg.norm((y - X @ bb).reshape(-1, 2), axis=1); s_ = max(1.4826 * float(np.median(R)), c_min)
        wn = np.where(R < 4.685 * s_, (1 - (R / (4.685 * s_)) ** 2) ** 2, 0.0); m_ = np.repeat(wn > 0, 2)
        if np.linalg.matrix_rank(X[m_]) < 3 or m_.sum() - 3 < 1: break
        w = wn
    m = np.repeat(w > 0, 2); Xm, ym = X[m], y[m]
    if len(ym) - 3 < 1 or np.linalg.matrix_rank(Xm) < 3: return leer
    bb = np.linalg.lstsq(Xm, ym, rcond=None)[0]; r = ym - Xm @ bb; s2 = max(float(r @ r) / (len(ym) - 3), (c_min / 2) ** 2)
    return float(bb[2]), float(np.sqrt(max((s2 * np.linalg.pinv(Xm.T @ Xm))[2, 2], 0.0))), float(np.sqrt(np.mean(r ** 2))), int((w > 0).sum())


def kopf_umriss(fotos, rast, F, s_, box, sonne, dmin, schwellen=None):
    """06.12.2026 (Fleck auto12051442#1, Sued-Konsolen ohne messbare Parallaxe, jede Seite aus EIGENEN Fotos): Ausladung d eines Kopfes aus dem dunklen
    Umriss je Einzelortho = Kopf + sichtbare Seitenflaeche + Schlagschatten. Stirn erscheint um d*a verschoben (a = (p - C)/C_w), Schattenrand um -d*k
    (k = (v.u, v.z) / v.n, v = Richtung zur Sonne); Breite = b0 + d*E_u, Hoehe = h0 + d*E_z (E = _spannweite). sonne[name] = dict(v (Modellrahmen) oder None,
    licht 'sonne' | 'nacht' | 'ohne_zeit', zeit_quelle). Fotos ohne Zeit/Nacht: Schatten unbekannt -> nicht im Ausgleich (Log). Serie vom selben Standpunkt
    = ein Blick. Je Schwelle q (UMRISS_Q) ein Ausgleich; Wert nur auf einem Plateau (>= UMRISS_PLATEAU_N Schwellen, Spanne < Druckmass), >= 3 Standpunkte,
    Ausdehnungen unterschiedlich (>= UMRISS_E_SPANNE). -> dict(d, streuung, fotos, plateau, je_foto, grund) (d None = kein Wert, grund sagt warum)."""
    o, dd, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); n3 = np.array([n[0], n[1], 0.0]); d3 = np.array([dd[0], dd[1], 0.0])
    u0, u1, z0, z1 = box; pu, pz = 0.5 * (u0 + u1), 0.5 * (z0 + z1); qs = tuple(schwellen or UMRISS_Q)
    je, grp = [], {}
    zl = dict(kandidaten=0, ohne_pixel=0, teil_abdeckung=0, abdeckung_voll=0, mit_umriss=0, mit_licht=0); sp_abd, sp_um = [], []   # 17.12.2026: Zaehlung je Filterstufe
    for nm, g, C in fotos:
        C = np.asarray(C, float); Cw = float((C[:2] - o) @ n) - s_
        if Cw < 2.0: continue
        zl["kandidaten"] += 1; A_, _, _, anteil = umriss_fenster(g, rast, box)
        if A_ is None or anteil < UMRISS_ABDECKUNG_MIN:
            zl["ohne_pixel" if anteil <= 0 else "teil_abdeckung"] += 1; continue
        zl["abdeckung_voll"] += 1; sz0 = ((sonne or {}).get(nm) or {}).get("sitzung")
        if not any(sz_ == sz0 and np.linalg.norm(c_ - C) < STANDPUNKT_M for sz_, c_ in sp_abd): sp_abd.append((sz0, C))
        a = ((pu - float((C[:2] - o) @ dd)) / Cw, (pz - float(C[2])) / Cw)
        so = (sonne or {}).get(nm) or dict(v=None, licht="ohne_zeit"); k = None; grund = ""
        if so.get("licht") == "sonne" and so.get("v") is not None:
            v = np.asarray(so["v"], float); vn = float(v @ n3)
            k = (float(v @ d3) / vn, float(v[2]) / vn) if vn > 0.05 else (0.0, 0.0)     # Sonne hinter der Wand: kein Schlagschatten auf dieser Wand
        elif so.get("licht") == "nacht": grund = "Nacht/Daemmerung (Kunstlicht, Schatten unbekannt) - nicht im Ausgleich"
        else: grund = "ohne Aufnahmezeit (Schatten unbekannt) - nicht im Ausgleich"
        mass = {q: umriss_im_foto(g, rast, box, q) for q in qs}
        if not any(mass.values()): continue                               # kein dunkler Umriss am Kasten (Abdeckung voll, s. o.)
        zl["mit_umriss"] += 1
        if not any(sz_ == so.get("sitzung") and np.linalg.norm(c_ - C) < STANDPUNKT_M for sz_, c_ in sp_um): sp_um.append((so.get("sitzung"), C))
        E = (_spannweite(a[0], None if k is None else k[0]), _spannweite(a[1], None if k is None else k[1]), _spannweite(a[0], None), _spannweite(a[1], None))
        top = next((mass[q] for q in reversed(qs) if mass[q] is not None), None)
        unv = [q for q in qs if schatten_unvollstaendig(mass[q], top, k, dmin)]
        mass = {q: (None if q in unv else m) for q, m in mass.items()}
        w_ = [0.0, a[0]] + ([] if k is None else [-k[0]]); v_ = [0.0, a[1]] + ([] if k is None else [-k[1]])
        off = {"mit Schatten": (min(w_), max(w_), min(v_), max(v_)), "ohne Schatten": (min(0.0, a[0]), max(0.0, a[0]), min(0.0, a[1]), max(0.0, a[1]))}
        je.append(dict(foto=nm, a=[round(a[0], 3), round(a[1], 3)], k=None if k is None else [round(k[0], 3), round(k[1], 3)], E=[round(E[0], 3), round(E[1], 3)],
                       zeit_quelle=so.get("zeit_quelle"), mass={str(q): (None if m is None else [round(float(x), 3) for x in m[:2]]) for q, m in mass.items()},
                       **({"schatten_unvollstaendig": unv} if unv else {}), **({"aus": grund} if grund else {})))
        if grund: continue
        zl["mit_licht"] += 1
        key = next((kk for kk in grp if kk[0] == so.get("sitzung") and np.linalg.norm(np.asarray(kk[1]) - C) < STANDPUNKT_M), None) or (so.get("sitzung"), tuple(C))
        grp.setdefault(key, []).append((mass, E, off))
    G = list(grp.values()); zl.update(standpunkte_abdeckung=len(sp_abd), standpunkte_umriss=len(sp_um), standpunkte_licht=len(G))
    if len(G) < 3:                                                        # 17.12.2026 (f03 Kasten z 34): Ursache = erste Filterstufe, die unter 3 Standpunkte faellt
        zt_ = (f"Fotos {zl['kandidaten']} Kandidaten, {zl['abdeckung_voll']} mit voller Abdeckung >= {UMRISS_ABDECKUNG_MIN:.0%} ({zl['teil_abdeckung']} teilweise, "
               f"{zl['ohne_pixel']} ohne Pixel im Fenster), {zl['mit_umriss']} mit Umriss, {zl['mit_licht']} davon mit bekanntem Licht; Standpunkte: "
               f"{len(sp_abd)} abgedeckt, {len(sp_um)} mit Umriss, {len(G)} mit Licht")
        if len(sp_abd) < 3: ursache = f"Abdeckung: nur {len(sp_abd)} Standpunkte decken das Umriss-Fenster voll (< 3) - Einzelortho-Auswahl/Abdeckung, nicht Licht"
        elif len(sp_um) < 3: ursache = f"Umriss: nur {len(sp_um)} Standpunkte mit dunklem Umriss am Kasten (< 3) bei {len(sp_abd)} abgedeckten"
        else: ursache = f"Licht: nur {len(G)} Standpunkte mit bekanntem Licht (< 3) bei {len(sp_um)} mit Umriss"
        return dict(d=None, je_foto=je, zaehlung=zl, grund=f"{ursache}; {zt_}")
    Es = np.array([g_[0][1] for g_ in G]); sp_ = float(max(np.ptp(Es[:, 0]), np.ptp(Es[:, 1])))
    if sp_ < UMRISS_E_SPANNE: return dict(d=None, je_foto=je, grund=f"Ausdehnungen (Blick/Sonne) zu aehnlich: Spanne {sp_:.2f} < {UMRISS_E_SPANNE}")
    dq = {}
    for q in qs:                                                          # je Schwelle zwei Lesarten: Umriss MIT Schlagschatten (E aus Blick + Sonne) oder OHNE
        kand_ = []                                                        # (Schatten heller als q * Wand) - es gilt die mit dem kleineren Rest
        for mit, (ie, iz) in (("mit Schatten", (0, 1)), ("ohne Schatten", (2, 3))):
            Z = []
            for L_ in G:
                ms = [m[q] for m, E, _ in L_ if m[q] is not None]
                if ms: Z.append((float(np.median([x[0] for x in ms])), float(np.median([x[1] for x in ms])), L_[0][1][ie], L_[0][1][iz]))
            if len(Z) >= 3 and max(np.ptp([z_[2] for z_ in Z]), np.ptp([z_[3] for z_ in Z])) >= UMRISS_E_SPANNE:
                d_, se, rms, nw = _umriss_fit(Z)
                if d_ is not None and nw >= 3: kand_.append((rms, d_, se, nw, mit))
        if kand_: r_ = min(kand_); dq[q] = (r_[1], r_[2], r_[3], r_[4], r_[0])
    best = umriss_plateau({q: v[0] for q, v in dq.items()}, qs, dmin)
    tab = {str(q): [round(v[0], 3), round(v[1], 3), v[2], v[3], round(v[4], 3)] for q, v in dq.items()}
    if len(best) < UMRISS_PLATEAU_N:
        return dict(d=None, je_foto=je, schwellen=tab, grund=f"kein stabiles Plateau im Schwellenband (laengstes {len(best)} < {UMRISS_PLATEAU_N} Schwellen mit Spanne < Druckmass {dmin:.3f})")
    ds = [dq[q][0] for q in best]; se = float(np.median([dq[q][1] for q in best]))
    rest = {q: v[0] for q, v in dq.items() if q not in best}                # zweites, getrenntes Plateau mit anderem d = Schwelle entscheidet -> kein Wert
    p2 = umriss_plateau(rest, [q for q in qs if q not in best], dmin)
    if len(p2) >= UMRISS_PLATEAU_N and abs(float(np.median([dq[q][0] for q in p2])) - float(np.median(ds))) >= dmin:
        return dict(d=None, je_foto=je, schwellen=tab, grund=f"zwei Plateaus im Schwellenband uneinig: q {best[0]}-{best[-1]} d {np.median(ds):+.3f} gegen q {p2[0]}-{p2[-1]} "
                                                               f"d {np.median([dq[q][0] for q in p2]):+.3f} (>= Druckmass) - Schwelle entscheidet, kein Wert")
    d_ = float(np.median(ds)); lage = {i: [] for i in range(4)}            # Kopf-Lage aus dem Umriss: Raender minus d * (Blick-/Schattenanteil je Rand)
    for q in best:
        for L_ in G:
            for m, E, off in L_:
                if m[q] is None or len(m[q]) < 6: continue
                o_ = off[dq[q][3]]
                for i, (rand, f_) in enumerate(((m[q][2], o_[0]), (m[q][3], o_[1]), (m[q][4], o_[2]), (m[q][5], o_[3]))): lage[i].append(rand - d_ * f_)
    kb = [round(float(np.median(lage[i])), 3) for i in range(4)] if all(lage[i] for i in range(4)) else None
    return dict(d=round(d_, 3), streuung=round(max(se, 0.5 * float(np.ptp(ds))), 3), fotos=int(min(dq[q][2] for q in best)),
                plateau=[best[0], best[-1]], lesart=sorted({dq[q][3] for q in best}), box=kb, schwellen=tab, je_foto=je, grund="")


def umriss_plateau(dq, qs, dmin):
    """Laengste Folge aufeinanderfolgender Schwellen qs mit Messwert dq[q] und Spanne(d) < dmin (Druckmass) -> Liste der Schwellen."""
    best = []
    for i in range(len(qs)):
        run = []
        for q in qs[i:]:
            if q not in dq or (run and np.ptp([dq[x] for x in run + [q]]) >= dmin): break
            run.append(q)
        if len(run) > len(best): best = run
    return best


def umriss_belegt(U, dmin):
    """Umriss-Messung belegt einen Vorsprung: d - KOPF_VETO_SIGMA * Streuung >= Druckmass."""
    return bool(U) and U.get("d") is not None and U["d"] - KOPF_VETO_SIGMA * U.get("streuung", 0.0) >= dmin


def kopf_tiefe_entscheiden(p, U, dmin):
    """Parallaxe p (ausladung_parallaxe) und Umriss U (kopf_umriss) -> dict(d, streuung, fotos, quelle, grund) bzw. dict(d=None, befund=...) bzw. None.
    Einig (|Differenz| <= 2 sigma): Umriss (misst die Stirn direkt). Uneinig: Ursache 'Fleck wandert zu kurz' belegt, wenn die Parallaxe zwischen 0 und dem
    Umriss liegt (dunkle Seitenflaeche: die Vorlagensuche folgt der Fleckmitte bzw. dem Inneren des Flecks, test_kopf_umriss.py Probe 5: 0,30 -> 0,05)
    -> Umriss; sonst (Parallaxe negativ oder groesser) Befund, kein Bau."""
    pu_ = p if p and p.get("d") is not None else None; uu = U if U and U.get("d") is not None else None
    if pu_ is None and uu is None: return None
    if uu is None: return dict(d=pu_["d"], streuung=pu_.get("streuung", 0.0), fotos=pu_.get("fotos", 0), quelle="parallaxe", grund="nur Parallaxe")
    if pu_ is None: return dict(d=uu["d"], streuung=uu["streuung"], fotos=uu["fotos"], quelle="umriss", grund="nur Umriss (Parallaxe nicht messbar)")
    sp, su = pu_.get("streuung", 0.0), uu["streuung"]
    if abs(pu_["d"] - uu["d"]) <= 2 * float(np.hypot(sp, su)):
        return dict(d=uu["d"], streuung=su, fotos=uu["fotos"], quelle="umriss", grund=f"Parallaxe {pu_['d']:+.3f} und Umriss {uu['d']:+.3f} einig")
    if uu["d"] > 0 and -2 * sp <= pu_["d"] <= uu["d"]:
        return dict(d=uu["d"], streuung=su, fotos=uu["fotos"], quelle="umriss",
                    grund=f"Parallaxe {pu_['d']:+.3f} zwischen 0 und Umriss-Ausladung {uu['d']:+.3f}: Fleck wandert zu kurz (dunkle Seitenflaeche, Vorlagensuche folgt "
                          f"der Fleckmitte, test_kopf_umriss Probe 5) - Umriss gilt")
    return dict(d=None, befund=f"Tiefe uneinig: Parallaxe {pu_['d']:+.3f} +- {sp:.3f} gegen Umriss {uu['d']:+.3f} +- {su:.3f} (> 2 Streuungen, Ursache offen) - kein Bau")


def vorlage_medoid(kand, tw, sw_):
    """Index der Vorlage = Foto mit der hoechsten MEDIAN-Korrelation seines Kopfausschnitts zu den anderen Fotos (Medoid), Gleichstand -> frontalstes.
    06.12.2026: das frontalste Foto (f00: Nachtfoto ov_0034 aus 110 m, Flutlicht von unten, Schlagschatten nach OBEN) sah anders aus als alle Tagfotos -
    jeder Versatz mass die Beleuchtung, nicht die Blickrichtung. -> (k0, Text)."""
    import cv2
    ti0, ti1, tj0, tj1 = tw; si0, si1, sj0, sj1 = sw_; n = len(kand)
    fr = min(range(n), key=lambda k: float(np.hypot(*kand[k][2])))
    if n < 3: return fr, "frontalstes Foto (< 3 Kandidaten)"
    M = np.full((n, n), np.nan)
    for i in range(n):
        Ti = kand[i][1][ti0:ti1, tj0:tj1].astype(np.float32)
        if float(Ti.std()) < 3.0: continue
        for j in range(n):
            if i != j: M[i, j] = float(cv2.minMaxLoc(cv2.matchTemplate(kand[j][1][si0:si1, sj0:sj1].astype(np.float32), Ti, cv2.TM_CCOEFF_NORMED))[1])
    med = np.array([np.nanmedian(r) if np.isfinite(r).any() else -1.0 for r in M])
    k0 = int(np.argmax(med))
    if med[fr] >= med[k0] - 1e-6: k0 = fr
    return k0, f"Medoid (Median-Korrelation {med[k0]:.2f}; frontalstes {kand[fr][0]} {med[fr]:.2f})"


def abgedeckt(g, rast, u0, u1, z, such):
    """Anteil belegter Pixel (> 0) des Graubilds g im Fenster u0..u1, z +- such (0 = kein Foto an der Stelle)."""
    ur, zr, c = rast; i0, i1 = max(0, int((zr - (z + such)) / c)), min(g.shape[0], int((zr - (z - such)) / c))
    j0, j1 = max(0, int((u0 - ur) / c)), min(g.shape[1], int((u1 - ur) / c))
    return float((g[i0:i1, j0:j1] > 0).mean()) if i1 > i0 and j1 > j0 else 0.0


def linie_verlaengern(K, fotos, rast, u_min, u_max, fenster=0.5, schritt=0.25, ref_l=1.5, dz_max=0.08, such=0.12):
    """ENDEN einer waagerechten Kante aus den EINZELFOTOS (25.11.2026, Kette 1122zd: Gesims Sued endete 0,5-1,5 m vor den Ecken - an den Ecken liegt die Kante
    zwischen dunklem Steinband und dunklen Eckquadern, der Sweep findet dort kaum Kantenpunkte; in den Fotos laeuft die Kupferleiste bis zur Ecke durch).
    Je Ende: in jedem Einzelfoto-Ortho die Kante im inneren Stueck (ref_l m am Ende) suchen -> z_i, Vorzeichen; dann fensterweise nach aussen: dieselbe Kante
    (|z - z_i| <= dz_max: Ober- ODER Unterkante derselben Leiste - an den Ecken kippt der Kontrast, Probe 25.11. Foto 217 +0,08 m; gleiches Vorzeichen) in >= MIN_FOTOS Fotos UND in >= der Haelfte der Fotos, die das Fenster abdecken -> Fenster belegt.
    Luecken <= LUECKE_M werden ueberbrueckt, Schluss an u_min/u_max (Wandzone). Schreibt K['u0'/'u1'] und K['verlaengert'] (alt, Fotos je Ende). Kein Foto -> nichts."""
    if not fotos or rast is None: return
    alt = (K["u0"], K["u1"]); info = {}
    for seite in (-1, 1):
        ende = K["u0"] if seite < 0 else K["u1"]
        ra, rb = (ende, min(ende + ref_l, K["u1"])) if seite < 0 else (max(ende - ref_l, K["u0"]), ende)
        refs = []
        for nm, g, C in fotos:
            r = kante_im_foto(g, rast, ra, rb, K["z"], such=0.15)
            if r is not None and abs(r[0] - K["z"]) <= 0.15:
                dg = durchgang_im_foto(g, rast, ra, rb, r[0]); refs.append((nm, g, r[0], r[2], 0.0 if dg is None else dg))
        if len(refs) < MIN_FOTOS: info["links" if seite < 0 else "rechts"] = dict(fotos=len(refs), grund="Kante im inneren Stueck in < MIN_FOTOS Einzelfotos"); continue
        neu = ende; x = ende; luecke = 0.0; belege = []
        while True:
            xa, xb = (x - fenster, x) if seite < 0 else (x, x + fenster)
            if (seite < 0 and xa < u_min - 1e-6) or (seite > 0 and xb > u_max + 1e-6): break
            n_ab = n_ok = 0; treffer = {}
            for k_, (nm, g, zi, sg, dg0) in enumerate(refs):
                if abgedeckt(g, rast, xa, xb, zi, such) < 0.9: continue
                n_ab += 1; r = kante_im_foto(g, rast, xa, xb, zi, such=such)
                if r is not None and abs(r[0] - zi) <= dz_max and r[2] == sg:
                    dg = durchgang_im_foto(g, rast, xa, xb, r[0])    # TOR128: Leiste = Sprung DURCHGEHEND im Fenster; Quaderlager-/Stossfugen (Ortsteine) sind unterbrochen
                    if dg is None or dg >= VERL_DURCHGANG * dg0: n_ok += 1; treffer[k_] = r[0]
            if n_ok >= MIN_FOTOS and n_ok >= 0.5 * n_ab:
                neu = xa if seite < 0 else xb; luecke = 0.0; belege.append(n_ok)
                for k_, zt in treffer.items(): refs[k_] = (refs[k_][0], refs[k_][1], zt, refs[k_][3], refs[k_][4])   # Linie verfolgen (Ortho-Schraeglage, Kontrastwechsel an den Ecken)
            else:
                luecke += schritt
                if luecke > LUECKE_M: break
            x += seite * schritt
        if seite < 0: K["u0"] = round(min(K["u0"], neu), 2)
        else: K["u1"] = round(max(K["u1"], neu), 2)
        info["links" if seite < 0 else "rechts"] = dict(fotos=len(refs), fenster=len(belege), fotos_min=min(belege) if belege else 0)
    if (K["u0"], K["u1"]) != alt: K["verlaengert"] = dict(alt=[alt[0], alt[1]], **info)


KAPPA_RESID_MAX = 0.1    # Residuen-MAD der kappa-Geraden (m): gemessen 29.11. Fehlkante Nord z 5,755 0,191 (zwei Lagerfugen 0,48 m auseinander), echte kappa-Kanten 0,019 / 0,054
KAPPA_GEGEN_SWEEP = 3.0  # kappa-Ausladung hoechstens so viele Sweep-IQR derselben Kante (gemessen 29.11.: 4 echte kappa-Kanten 1129a/b 0,5-1,8, Fehlkante Nord z 5,755 4,7)
STUFE_UNTER = (0.2, 0.6) # Streifen unter der Unterseite eines Einzelkanten-Bandes (m): dort muss die Wand zurueckspringen (30.11.: echte Baender 0,0-0,05 m, Phantom Sued z 2,34 0,18-0,22 m)
STUFE_ANTEIL = 1.0       # Sweep-Median im Streifen >= so viel x Ausladung -> Wandstufe (Sockel/Bossenfeld), kein Band (30.11., Blindpruefung Befund 10)
KOPF_VETO_SIGMA = 2.0    # Kopf aus dem Sweep, dessen Parallaxe (>= MIN_FOTOS Fotos) mit d + 2 Streuung unter dem Druckmindestmass liegt = steht nicht vor (30.11., Befund 12: d -0,049 +- 0,003, 33 Fotos)
SICHT_RING_M = 0.6      # 06.12.2026: Umkreis um einen Kopf-Haufen (m), in dem ein Referenzfoto mit >= 3 Sweep-Punkten (beliebige Tiefe) die Stelle SIEHT. ANNAHME: gut eine
                        # Kopfbreite (KOPF_MAX_B) Rand - gemessen f01 1206: echte Koepfe 19/24, 19/28, Phantome 3/24, 4/19 (Fleck auto12051636#2); Test tools/test_kopf_fotomehrheit.py
RING_M = 0.6            # Parallaxe: Wandring um den Kopf (m je Seite) als Bezug des Versatzes (06.12.2026, Registrierversatz der Einzelorthos)
RING_STD = 6.0          # Ringvorlage braucht Struktur (Grauwert-Streuung), sonst Bezug Ortho-Flaeche wie bisher
RING_NCC = 0.5          # Ringtreffer mindestens so sicher (ANNAHME, wie MIN_NCC-Rueckfall)
STANDPUNKT_M = 1.0      # Kamerazentren naeher = derselbe Standpunkt (Serie), zaehlt als ein Blick
SUCH_KLEIN = 0.25       # Parallaxe: zweiter Versuch mit kleinerem Suchfenster, wenn am Bildrand/neben Verdeckung < MIN_FOTOS Fotos das grosse Fenster decken (30.11. Befund 12: Kopf f03 u -1,7 neben dem Treppenturm)


def stufe_statt_band(B, u, z, w, ref, unter=STUFE_UNTER, anteil=STUFE_ANTEIL):
    """30.11.2026 (Blindpruefung wand1 Befund 10, Sued u 1,7..3,95 z 2,34: zwei Platten vor rauem Buckelquadermauerwerk): ein Band aus EINER vorstehenden Kante
    (kein Kantenpaar, Unterseite nur angenommen) ist nur dann ein Band, wenn die Wand UNTER ihm zurueckspringt. Steht der Sweep im Streifen unter der Unterseite
    genauso weit vor (Median >= anteil x Ausladung), ist die Kante die Oberkante einer vorstehenden FLAECHE (Sockel, Bossenfeld) - deren Gestalt gehoert dem
    Wandrelief, nicht einer Leiste. Liefert den Verwerfungsgrund oder None (auch, wenn der Streifen zu duenn belegt ist: dann entscheidet die alte Regel)."""
    einzel = len(B.get("kanten", [])) == 1 and B.get("annahmen") and str(B["annahmen"][0]).startswith("Hoehe nicht als Kantenpaar")
    if not einzel and B.get("unterseite_annahme") != "unterkante": return None   # 06.12.2026 KET105: auch Stirn-Unterkante ohne Wandanschluss (Streifen unter ihr)
    z_u = float(B["z0"]); m = (u >= B["u0"]) & (u <= B["u1"]) & (z >= z_u - unter[1]) & (z <= z_u - unter[0])
    if m.sum() < MIN_PUNKTE or len(np.unique(ref[m])) < MIN_FOTOS: return None
    med = float(np.median(w[m])); a_ = float(B["ausladung"])
    if med >= anteil * a_:
        return (f"Wandstufe statt Band: Sweep {unter[0]:.1f}-{unter[1]:.1f} m unter der Unterseite steht {med:+.3f} m vor (>= {anteil:.1f} x Ausladung {a_:.3f}; "
                f"{int(m.sum())} Punkte, {len(np.unique(ref[m]))} Fotos) - kein Ruecksprung, Oberkante einer vorstehenden Flaeche")
    return None


def ausladung_belegt(B):
    """Was an der Quelle belegt ist: gebaute Ausladung, bei kappa-Kanten hoechstens d - Streuung (untere Grenze) - eine Uebertragung baut nie mehr."""
    a_ = float(B["ausladung"])
    for k in B.get("kanten", []):
        kp = k.get("kappa") if isinstance(k.get("kappa"), dict) else {}
        if "d" in kp and str(k.get("aus") or k.get("ausladung_aus") or "").startswith("kappa"): a_ = min(a_, float(kp.get("d_wand", kp["d"])) - float(kp["streuung"]))
    return a_


def kappa_sicher(kp):
    """kappa-Messung, die fuer sich entscheiden darf: >= MIN_FOTOS Fotos, Blickspanne >= K_SPANNE, Residuen-MAD <= KAPPA_RESID_MAX (wie 'kappa sicher flach')."""
    return ("d" in kp and "streuung" in kp and int(kp.get("fotos") or 0) >= MIN_FOTOS and float(kp.get("spanne", 0.0)) >= K_SPANNE
            and float(kp.get("resid_mad", KAPPA_RESID_MAX + 1.0)) <= KAPPA_RESID_MAX)


def sweep_gegen_kappa(K, dmin):
    """07.12.2026 TOR127 (Stand 1207 Nord f00 z 11,838: Sweep-Median 0,465 (q25 0,135, 35 Fotos) gegen kappa 0,074 +- 0,007 (28 Fotos, Spanne 1,37) -> Band 0,47 m
    = Schlagschatten der Galerie auf der Quaderwand; f00 z 27,47/27,307 Gesims unter der Uhr 0,4 m statt duennem Band; f01 z 15,009 Georgsbild; 1206d f01 z 5,966
    Bossenquader). Der Sweep-Median mittelt Tiefen eines Hoehenbandes (Schatten, Nachbarkanten ziehen mit), kappa trianguliert DIESE Kante je Einzelfoto -
    Kernmethode: die genauere Messung. Widerspruch = die sichere Parallaxe liegt mit + KOPF_VETO_SIGMA Streuungen noch unter dem Sweep-q25 (drei Viertel der
    Sweep-Punkte sicher davor). Dann entscheidet kappa allein mit +-KOPF_VETO_SIGMA (keine neue Schwelle; Gegenstueck zu KAPPA_GEGEN_SWEEP):
    sicher vor (d - 2s >= Druckmass) -> kappa; sicher flach (d + 2s < Druckmass) -> flach; dazwischen -> unbestimmt (Fotos uneinig: nicht bauen).
    Misst kappa die Nachbarkante (z_fremd, TOR45), gilt deren Parallaxe ('fremd') als einzige Einzelfoto-Messung im Fenster: Widerspruch -> 'nachbar'.
    -> dict fuer K.update oder None (kein Widerspruch / kappa nicht sicher: Sweep entscheidet wie bisher). OHNE_SWEEP_GEGEN_KAPPA=1 = alter Weg."""
    if os.environ.get("OHNE_SWEEP_GEGEN_KAPPA") == "1": return None
    kp = K.get("kappa") or {}
    fremd = "z_fremd" in kp
    m = kp.get("fremd") if fremd else kp
    if not isinstance(m, dict) or not kappa_sicher(m): return None
    d_, s_ = float(m.get("d_wand", m["d"])), float(m["streuung"])
    if not float(K["w_q25"]) > d_ + KOPF_VETO_SIGMA * s_: return None
    wo = (f"Sweep-Median {K['w_med']:+.3f} (q25 {K['w_q25']:+.3f}, {K['fotos']} Fotos) widerspricht sicherer Parallaxe {d_:+.3f} +- {s_:.3f} "
          f"({m.get('fotos')} Fotos, Spanne {float(m['spanne']):.2f})")
    if fremd: return dict(ausladung=None, ausladung_aus=f"{wo} der Nachbarkante z {float(kp['z_fremd']):.3f} - Einzelfotos sehen hier keine eigene Kante", zustand="nachbar")
    if d_ - KOPF_VETO_SIGMA * s_ >= dmin and d_ <= MAX_AUSLADUNG:
        return dict(ausladung=round(d_, 3), ausladung_aus=f"kappa ({m['fotos']} Fotos, +-{s_:.3f}); {wo}", zustand="vor")
    if d_ + KOPF_VETO_SIGMA * s_ < dmin:
        return dict(ausladung=0.0, ausladung_aus=f"kappa sicher flach; {wo}", zustand="flach")
    return dict(ausladung=None, ausladung_aus=f"{wo} - kappa weder sicher vor noch sicher flach (Druckmass {dmin:.3f}): Fotos uneinig, nicht bauen", zustand="unbestimmt")


def ausladung_entscheiden(K, dmin):
    """Schritt 3: setzt K['ausladung'] (m, 0 = flach), K['ausladung_aus'] und K['zustand'] ('vor', 'flach', 'unbestimmt', 'unterbrochen' = kappa an Schrift/Bild).
    Reihenfolge (Lauf 1122 an der Kopie 24.11.: kappa-d flacher Farbkanten streute -0,32..+0,05 m - Registrierfehler der Einzelorthos wie in sohlbank_aus_fotos
    beschrieben): (1) Sweep eindeutig (Median >= Druckmindestmass, q25 >= 0; flach: |Median| < Druckmindestmass und IQR < 2x), (2) kappa nur als Beleg FUER eine Ausladung (Streuung <= 50 %), (3) sonst unbestimmt.
    07.12.2026 TOR127: (1) gilt nicht, wenn eine SICHERE kappa-Messung an dieser Kante dem Sweep widerspricht (sweep_gegen_kappa) - dann entscheidet kappa mit +-2 Sigma."""
    w_ = sweep_gegen_kappa(K, dmin) if K["fotos"] >= MIN_FOTOS and K["w_q25"] >= 0 and K["w_med"] >= dmin else None
    if w_ is not None: K.update(w_); return
    if K["fotos"] >= MIN_FOTOS and K["w_q25"] >= 0 and K["w_med"] >= dmin:
        K.update(ausladung=round(min(K["w_med"], MAX_AUSLADUNG), 3), ausladung_aus=f"Sweep-Median ({K['fotos']} Fotos, q25 {K['w_q25']:+.2f})", zustand="vor"); return
    if abs(K["w_med"]) < dmin and K["w_q75"] - K["w_q25"] < 2 * dmin:
        K.update(ausladung=0.0, ausladung_aus=f"Sweep flach (Median {K['w_med']:+.3f}, IQR {K['w_q75'] - K['w_q25']:.3f})", zustand="flach"); return
    kp = K.get("kappa") or {}
    if "z_fremd" in kp:
        # 01.12.2026 TOR45 (kappa_nachbar_pruefen): die Einzelfotos sehen an dieser Hoehe keine eigene Kante, sondern die Nachbarkante -> nicht 'unbestimmt'
        # (sonst baut ausladung_uebertragen das Profil einer anderen Wand auf das Sweep-Phantom: Nord z 27,91 bekam von f03 ein 1,13-m-Gesims), sondern 'nachbar'.
        K.update(ausladung=None, ausladung_aus=str(kp.get("fehler", "kappa misst die Nachbarkante")), zustand="nachbar"); return
    if "d" in kp:
        d_, s_ = kp.get("d_wand", kp["d"]), kp["streuung"]
        iqr_ = max(K["w_q75"] - K["w_q25"], 1e-3)
        dg_ = K.get("durchgang")
        if dmin <= d_ <= MAX_AUSLADUNG and s_ <= 0.5 * d_ and dg_ is not None and dg_ < DURCHGANG_MIN:
            # 30.11.2026 Sued f01 z 18,02 (Kette 1130): kappa 0,125 +- 0,021 (11 Fotos) an der gemalten Inschrift/Heiligenschein - der Zeilenmedian sieht einen Sprung,
            # je Spalte springt es nur an Buchstaben (Durchgang 0,38). Ohne durchgehende Kante kein Linien-Bauteil (sonst Partner der echten Leiste -> 1,2-m-Platte).
            K.update(ausladung=None, ausladung_aus=f"kappa {d_:+.3f} an unterbrochener Kante (Durchgang {dg_:.2f} < {DURCHGANG_MIN} in {K.get('durchgang_fotos')} Fotos: Schrift/Bild/Steinkoepfe, keine Leiste)", zustand="unterbrochen"); return
        if dmin <= d_ <= MAX_AUSLADUNG and s_ <= 0.5 * d_ and d_ / iqr_ > KAPPA_GEGEN_SWEEP:
            # 29.11.2026 Nord f00 z 5,755 (Kette 1129b): kappa 0,752 +- 0,148 (28 Fotos), Sweep Median +0,058 IQR 0,159 (24 Fotos), Foto: glatte Quader am Bogenansatz,
            # kein Balken; dieselbe Kante 1129a: kappa -0,049 (28 Fotos) - kappa folgt je Foto einer anderen Lagerfuge. Eine Ausladung von mehr als KAPPA_GEGEN_SWEEP
            # Sweep-IQR widerspricht der Sweep-Verteilung derselben Kante -> Fotos uneinig -> unbestimmt (nicht bauen), nicht kappa.
            K.update(ausladung=None, ausladung_aus=f"kappa {d_:+.3f} widerspricht Sweep (Median {K['w_med']:+.3f}, IQR {iqr_:.3f}: {d_ / iqr_:.1f} x > {KAPPA_GEGEN_SWEEP}) - Fotos uneinig", zustand="unbestimmt"); return
        if dmin <= d_ <= MAX_AUSLADUNG and s_ <= 0.5 * d_: K.update(ausladung=round(d_, 3), ausladung_aus=f"kappa ({kp['fotos']} Fotos, +-{s_:.3f})", zustand="vor"); return
        # 04.12.2026 BAUWEISE-Luecke (Kette 1204a #133 Verdachung f00 z 9,39 = TOR30-Phantom Lagerfuge, #139 Band f01 z 6,06 = Lagerfuge zwischen Buckelquadern,
        # Bild /media/oem/rcdaten/tmp/bw_luecken_1204/f01_band_z6.jpg): kappa SICHER flach - obere Grenze d + KOPF_VETO_SIGMA x Streuung unter dem Druckmindestmass,
        # aus >= MIN_FOTOS Fotos mit Blickspanne >= K_SPANNE (-0,048 +- 0,008 aus 11 Fotos, -0,034 +- 0,006 aus 24) - ist eine Foto-MESSUNG an DIESER Wand, keine
        # Luecke: Kante flach, kein Bauteil, keine Uebertragung einer fremden Ausladung (dieselbe Regel wie der Kopf-Veto: Parallaxe sicher hinter dem Druckmass).
        # Der Bias von 24.11. (flache Farbkanten -0,32..+0,05) war Streuung, nicht Lage - grosse Streuung bleibt unbestimmt. Alle kappa-belegten echten Kanten
        # 1204a liegen mit d + 2 Streuung >= Druckmindestmass (Gesims f00 0,117, Band f03 0,058 +- 0,012, Verdachung f01 0,122/0,165).
        if (int(kp.get("fotos") or 0) >= MIN_FOTOS and float(kp.get("spanne", 0.0)) >= K_SPANNE and float(kp.get("resid_mad", 0.0)) <= KAPPA_RESID_MAX
                and d_ + KOPF_VETO_SIGMA * s_ < dmin):
            K.update(ausladung=0.0, ausladung_aus=f"kappa sicher flach ({kp['fotos']} Fotos, {d_:+.3f} +- {s_:.3f}, obere Grenze {d_ + KOPF_VETO_SIGMA * s_:+.3f} < Druckmindestmass {dmin:.3f})",
                     zustand="flach"); return
        # kappa 'flach' mit grosser Streuung entscheidet NICHT (Bias der Einzelorthos, s. o.) - Kante bleibt unbestimmt -> Uebertragung/Fotoauftrag
    K.update(ausladung=None, ausladung_aus="weder Sweep noch kappa eindeutig", zustand="unbestimmt")


# ------------------------------------------------------------------ 4. Profile
def ueberlapp(a, b): return max(0.0, min(a["u1"], b["u1"]) - max(a["u0"], b["u0"])) >= 0.5 * min(a["u1"] - a["u0"], b["u1"] - b["u0"])


def profile_bilden(kanten, dmin):
    """Vorstehende Kanten -> Profile (Liste von Kantengruppen). Wandanschluss = naechste flache Kante darunter (<= PAAR_MAX_M, gleich lang: >= 70 %% Ueberlappung,
    Unterseite/Unterkante des Bandes) bzw. darueber (<= min(PAAR_MAX_M, 2 x Ausladung), Abdeckung)."""
    vor = sorted([k for k in kanten if k["zustand"] == "vor"], key=lambda k: k["z"]); gr = []
    for k in vor:
        for g in gr:
            if any(abs(k["z"] - x["z"]) <= PAAR_MAX_M and ueberlapp(k, x) for x in g): g.append(k); break
        else: gr.append([k])
    out = []
    for g in gr:
        amax = max(x["ausladung"] for x in g); flach = [k for k in kanten if k["zustand"] == "flach" and any(ueberlapp(k, x) for x in g)]
        zlo, zhi = min(x["z"] for x in g), max(x["z"] for x in g); anschl = []
        gl = lambda k: min(k["u1"], max(x["u1"] for x in g)) - max(k["u0"], min(x["u0"] for x in g)) >= 0.7 * min(k["u1"] - k["u0"], max(x["u1"] for x in g) - min(x["u0"] for x in g))
        # 06.12.2026 TOR97 (Lauf main1206b f03 z 26,83: Sweep-Median -0,006 aus 63 Fotos, IQR 0,175 knapp ueber 2 x Druckmass, kappa nur 3 Fotos +-0,72 -> 'unbestimmt';
        # das Gesims verlor seine Unterkante -> 0,17 m statt 0,79 m, die Kante bekam ein fremdes f01-Profil): als UNTERER Wandanschluss genuegt eine Kante, deren
        # Sweep-Median an der Wand liegt (|Median| < Druckmass) und deren Form >= MIN_FOTOS Fotos belegen - sie steht nicht vor; nur die Streuung verhindert 'flach'.
        # Die Ausladung kommt weiter nur aus den 'vor'-Kanten; Herleitung als ANNAHME im Bauteil. OHNE_ANSCHLUSS_WANDNAH=1 = alter Weg.
        wn = [] if os.environ.get("OHNE_ANSCHLUSS_WANDNAH") == "1" else [k for k in kanten if k["zustand"] == "unbestimmt" and abs(float(k.get("w_med", 1.0))) < dmin
                                                                            and int(k.get("fotos") or 0) >= MIN_FOTOS and any(ueberlapp(k, x) for x in g)]
        # 06.12.2026 KET105 (Kurzkette kurz_20261206_171751 f00 Nord: Oberkante z 27,749 'vor' 0,081 (kappa 17 Fotos), Unterkante z 27,505 Sweep-Median +0,144 aus
        # 14 Fotos, q25 -0,006 (Stirn + Untersicht im selben Band) -> 'unbestimmt'; das Gesims bekam die 45-Grad-Unterseite 27,668 und stufe_statt_band mass 0,2-0,6 m
        # darunter nur die EIGENEN Stirnpunkte (glatter Putz darunter ohne Sweep-Punkte) -> 'Wandstufe' -> verworfen; Foto: dunkles Band 27,48..27,66): eine
        # unbestimmte Kante direkt unter der Gruppe, deren EIGENER Sweep-Median vor der Wand liegt (>= Druckmass, >= MIN_FOTOS Fotos, kappa nicht sicher dahinter),
        # ist die UNTERKANTE DER STIRN. Lage = ihre Fotokante; Ausladung = gemessene der Kante darueber (ANNAHME senkrechte Stirn, im Bauteil). OHNE_UNTERKANTE_STIRN=1 = alter Weg.
        uk = []
        if os.environ.get("OHNE_UNTERKANTE_STIRN") != "1":
            def _hinter(k):
                kp = k.get("kappa") or {}
                return "d" in kp and float(kp.get("d_wand", kp["d"])) + KOPF_VETO_SIGMA * float(kp.get("streuung", 0.0)) < 0.0
            g0 = min(g, key=lambda x: x["z"])
            uk = [k for k in kanten if k["zustand"] == "unbestimmt" and float(k.get("w_med", -1.0)) >= dmin and int(k.get("fotos") or 0) >= MIN_FOTOS
                  and zlo - PAAR_MAX_M <= k["z"] < zlo and gl(k) and not _hinter(k)]
            uk = [max(uk, key=lambda k: k["z"])] if uk else []
            for k in uk:
                kp = k.get("kappa") or {}
                k.update(zustand="unterkante", ausladung=g0["ausladung"], ausladung_aus=(
                    f"ANNAHME Unterkante der Stirn z {k['z']:.3f} unter Kante z {g0['z']:.3f}: Ausladung {g0['ausladung']:.3f} der Kante darueber ({g0['ausladung_aus']}), "
                    f"senkrechte Stirn; eigene Messung: Sweep-Median {float(k['w_med']):+.3f} aus {k['fotos']} Fotos (q25 {float(k['w_q25']):+.3f})"
                    + (f", kappa {float(kp.get('d_wand', kp['d'])):+.3f} +- {float(kp['streuung']):.3f} ({kp.get('fotos')} Fotos)" if "d" in kp else "")))
            if uk: zlo = uk[0]["z"]
        unten = [k for k in flach + wn if zlo - PAAR_MAX_M <= k["z"] < zlo and gl(k)]; oben = [k for k in flach if zhi < k["z"] <= zhi + min(PAAR_MAX_M, 2 * amax) and gl(k)]
        if unten: anschl.append(max(unten, key=lambda k: k["z"]))
        if oben: anschl.append(min(oben, key=lambda k: k["z"]))
        out.append(dict(vor=g, anschluss=anschl, unterkante=uk))
    return out


def bauteil_aus_profil(P, breite, elemente, dmin):
    """Profil -> Bauteil-Eintrag (typ, u0, u1, z0, z1, profil [[z, a], ...], annahmen)."""
    g = P["vor"]; an = P["anschluss"]; uk = P.get("unterkante") or []; ann = []
    pts = sorted([(x["z"], x["ausladung"]) for x in g + uk] + [(x["z"], 0.0) for x in an])
    ann += [x["ausladung_aus"] for x in uk]                            # 06.12.2026 KET105 (profile_bilden): Unterkante der Stirn, Herleitung als ANNAHME
    z_lage = None
    for x in an:
        if x.get("zustand") == "unbestimmt":                           # 06.12.2026 TOR97 (profile_bilden): Wandanschluss aus Sweep-Median, nicht 'flach'
            ann.append(f"ANNAHME Wandanschluss z {x['z']:.2f}: Sweep-Median {float(x.get('w_med', 0.0)):+.3f} an der Wand aus {x['fotos']} Fotos, Streuung "
                       f"(IQR {float(x.get('w_q75', 0.0)) - float(x.get('w_q25', 0.0)):.3f}) zu gross fuer 'flach' - steht nicht vor, Lage aus den Fotokanten")
            # 06.12.2026 TOR102 (Lauf main1206c f03: Anschluss z 26.83 unter der Plattenkante 27.584/0.102 -> bauteile.linien_profil = KONVEXE HUELLE -> 0,75 m
            # hohe Schraege dz/da 7,4, die kein Foto zeigt; Endmodell-Tor Gesims West F1 0.87 -> 0.13): der wandnahe Anschluss belegt nur 'steht nicht vor' - die
            # Flaeche bis zur naechsten vorstehenden Kante ist ungemessen. Liegt er tiefer als 45 Grad unter ihr, gilt wie bei einer Einzelkante die 45-Grad-
            # Unterseite (ANNAHME, druckbar); die Steinlage darunter steht buendig, das Bauteil behaelt seine Lage (z0) aus den Fotokanten. OHNE_ANSCHLUSS_KEIL=1 = alter Weg.
            v_ = min((y for y in g if y["z"] > x["z"]), key=lambda y: y["z"], default=None)
            if v_ is not None and os.environ.get("OHNE_ANSCHLUSS_KEIL") != "1" and v_["z"] - x["z"] > float(v_["ausladung"]) + 1e-6:
                z45 = round(float(v_["z"]) - float(v_["ausladung"]), 3)
                pts = sorted([p for p in pts if p != (x["z"], 0.0)] + [(z45, 0.0)]); z_lage = x["z"] if z_lage is None else min(z_lage, x["z"])
                ann.append(f"ANNAHME Steinlage z {x['z']:.2f}..{z45:.2f} buendig (Wandanschluss steht nicht vor, Flaeche bis zur Kante z {v_['z']:.2f} ungemessen): "
                           f"Unterseite als 45-Grad-Schraege = gemessene Ausladung {float(v_['ausladung']):.2f} m statt Keil ueber die ganze Lage")
    u0 = float(np.median([x["u0"] for x in g])); u1 = float(np.median([x["u1"] for x in g]))
    if len(g) == 1 and not an and not uk:                              # nur eine Kante: Hoehe nicht gemessen -> aus der gemessenen Ausladung (45 Grad), ANNAHME
        z, a = pts[0]; pts = [(round(z - a, 3), 0.0), (z, a)]
        ann.append(f"Hoehe nicht als Kantenpaar gemessen: Unterseite als 45-Grad-Schraege = gemessene Ausladung {a:.2f} m (Herleitung: einzige Kante z {z:.2f}, Ausladung {g[0]['ausladung_aus']})")
    if pts[-1][1] > 0:                                                 # Oberseite: Abdeckung mindestens Druckmindestmass dick
        pts.append((round(pts[-1][0] + dmin, 3), pts[-1][1])); ann.append(f"Abdeckplatte ueber der obersten Kante {dmin:.3f} m = Druckmindestmass (keine Kante darueber gemessen)") if not an or max(x['z'] for x in an) < pts[-2][0] else None
    lang = u1 - u0
    if lang >= GESIMS_ANTEIL * breite: typ = "gesims"
    elif any(e_["u0"] < u1 and u0 < e_["u1"] and 0 <= min(p[0] for p in pts) - e_["z1"] <= 3.0 for e_ in elemente): typ = "verdachung"
    else: typ = "band"
    fotos = max(x["fotos"] for x in g)
    z0_ = min([p[0] for p in pts] + ([z_lage] if z_lage is not None else []))      # TOR102: Bauteil-Lage = Steinlage (buendiger Teil nicht im Profil)
    B = dict(typ=typ, art=typ, u0=round(u0, 3), u1=round(u1, 3), z0=round(z0_, 3), z1=round(max(p[0] for p in pts), 3),
             profil=[[round(z_, 3), round(a_, 3)] for z_, a_ in pts], ausladung=round(max(p[1] for p in pts), 3), fotos=fotos,
             kanten=[dict(z=x["z"], u0=x["u0"], u1=x["u1"], ausladung=x["ausladung"], aus=x["ausladung_aus"], fotos=x["fotos"], punkte=x["punkte"], kappa=x.get("kappa")) for x in g + uk + an],
             annahmen=[x for x in ann if x])
    if uk and not an: B["unterseite_annahme"] = "unterkante"            # Unterseite nicht als Wandanschluss gemessen -> stufe_statt_band prueft unter der Unterkante
    return B


def _profil_a(profil, zq):
    """Ausladung des Profils (stueckweise linear) bei zq; ausserhalb z0..z1 = 0 (Wand)."""
    pr = sorted((float(a), float(b)) for a, b in profil)
    if not pr or zq < pr[0][0] or zq > pr[-1][0]: return 0.0
    return float(np.interp(zq, [p[0] for p in pr], [p[1] for p in pr]))


def _ohne_unsichtbare_oberseite(zeilen, ib, wm, rm, kam_z, dmin):
    """17.12.2026 P-W-Rueckschritt (Kurzkette kurz_20261217_004231, Finder 'bestenliste@x3.2y21.6z27.4 gewachsen x5.80', Bild: duennes Band mit dunkler
    Unterseite -> breite helle Schraege). KLASSE: Sweep-Zeilen einer EINZIGEN waagerechten Kante verschmieren entlang der Sichtstrahlen (waagerechte Kante:
    Hoehe und Tiefe gekoppelt, Kameras von unten -> weiter vor = tiefer; West f03: dieselbe Bildkante liegt auf (27,27|0,21), (27,40|0,105), (27,68|0,10)).
    Steht eine Zeile um mehr als das Druckmass weiter vor als die flachste GEMESSENE Zeile darueber (nicht das Profil: dessen Unterseite ist ANNAHME), ergibt
    das Profil eine nach OBEN gewandte Flaeche, die nur eine Kamera hoeher als die Zeile sieht. Haben < MIN_FOTOS Zeilen-Kameras diese Hoehe (bzw. sind die
    Kamerahoehen unbekannt), ist es keine Fotokante einer Flaeche: die Zeile, alle darunter und der ganze Anstieg darueber (Zeilen > flachste + halbes
    Druckmass) fallen weg. Schwellen = Druckmass (unter dem Druckmass ist eine Stufe nicht baubar, wie kanten_finden). Von oben nach unten."""
    def von_oben(s, b):
        if kam_z is None: return False
        r_ = np.unique(rm[s]); r_ = r_[(r_ >= 0) & (r_ < len(kam_z))]
        return int(np.sum(np.asarray(kam_z, float)[r_] > (b + 1) * Z_BIN)) >= MIN_FOTOS
    aus = dict(zeilen); a_min = None; folge = []                          # folge = gemessene Zeilen von oben nach unten (b, Median)
    for b in sorted(np.unique(ib), reverse=True):
        s = ib == b
        if s.sum() < MIN_PUNKTE: continue
        med = float(np.median(wm[s])); folge.append((b, med))
        if a_min is not None and b in zeilen and med - a_min > dmin and not von_oben(s, b):
            anstieg = b
            for c, m_ in reversed(folge[:-1]):                            # Anstieg nach oben zuruecklaufen, solange die Zeile ueber der flachsten liegt
                if m_ - a_min > 0.5 * dmin: anstieg = c
                else: break
            weg = sorted(c for c in aus if c <= anstieg)
            for c in weg: aus.pop(c)
            print(f"  Nase-Zeile z {b * Z_BIN:.2f} ({med:+.3f}) steht > Druckmass vor der flachsten Zeile darueber ({a_min:+.3f}): nach oben gewandte Flaeche, "
                  f"keine Kamera von oben -> Sichtstrahl-Schmiere, Zeile(n) <= z {(anstieg + 1) * Z_BIN:.2f} verworfen", flush=True)
            break
        a_min = med if a_min is None else min(a_min, med)
    return aus


def nase_aus_zeilen(B, u, z, w, ref, kanten, dmin, kam_z=None):
    """17.12.2026 P-W (Kurzkette kurz_20261216_224400, Gesims West f03; Nord f00 und V3 genauso 'Ausladung 0,10'): kanten_finden vereint Nachbarzeilen
    mit Tiefenschritt <= Druckmass - eine schraeg/gestuft zuruecklaufende Gesimsfront (Sweep-Zeilen z 27,20-27,50: +0,19 +0,23 +0,20 +0,15 +0,11 +0,10, 28-37
    Fotos) wird EINE Kante, ihr Median nimmt die haeufigste hintere Tiefe (+0,10): die NASE fehlt, das Gesims ist zu flach (0,17 m statt ~0,45 m hoch).
    Nachmessung am gebauten Bauteil mit denselben Fotokanten (Ebenen-Sweep): 5-cm-Zeilen von z0 - PAAR_MAX_M bis z1 im Bauteil-u-Bereich (ohne RAND_M an den
    Enden: Ortsteine); eine Zeile steht VOR dem Profil, wenn >= MIN_PUNKTE Punkte, >= MIN_FOTOS Fotos und ihr q25 (drei Viertel der Punkte) >= Profil + Druckmass.
    Nur Zeilenlaeufe, die das Bauteil beruehren (zusammenhaengend, keine fremde Leiste darunter) und mindestens Druckmass hoch sind (1 Zeile = 5 cm nicht). Veto: eine SICHERE kappa-Kante (kappa_sicher) dieser Wand
    <= 2 Zeilen daneben, deren obere Grenze d + KOPF_VETO_SIGMA Streuung die Zeile um mehr als das Druckmass unterschreitet (Fotos uneinig: nicht bauen).
    Profil = obere Huelle aus altem Profil und Zeilen-Medianen (bauteile.linien_profil baut die konvexe Huelle). Aendert B in place, liefert Vermerk oder None.
    kam_z (Kamerahoehe je ref): Zeilen, die eine nach OBEN gewandte Flaeche ergaeben, gelten nur mit >= MIN_FOTOS Kameras ueber der Zeile (_ohne_unsichtbare_oberseite,
    17.12.2026 P-W-Rueckschritt kurz_20261217_004231). OHNE_NASE_AUS_ZEILEN=1 = alter Weg, OHNE_NASE_SICHT=1 = ohne Sichtbarkeitspruefung (Stand 5e7dfe686)."""
    if os.environ.get("OHNE_NASE_AUS_ZEILEN") == "1" or not B.get("profil"): return None
    u0, u1 = float(B["u0"]), float(B["u1"])
    if u1 - u0 > 4 * RAND_M: u0, u1 = u0 + RAND_M, u1 - RAND_M
    # Unter z0 nur suchen, wenn die Unterseite ANNAHME ist (45-Grad-Unterseite, Unterkante der Stirn, Steinlage-Keil) - eine GEMESSENE Unterkante
    # (Sued f01 z 26,85 'vor' aus 50 Fotos) begrenzt das Bauteil; was darunter vorsteht, ist ein eigenes Bauteil (eigene Kanten), kein Teil dieses Profils.
    unten_offen = any(str(a).startswith(("Hoehe nicht als Kantenpaar", "ANNAHME Unterkante der Stirn", "ANNAHME Steinlage")) for a in B.get("annahmen", []))
    zlo, zhi = float(B["z0"]) - (PAAR_MAX_M if unten_offen else 0.0), float(B["z1"])
    m = (u >= u0) & (u <= u1) & (z >= zlo) & (z < zhi)
    if m.sum() < MIN_PUNKTE: return None
    ib = np.floor(z[m] / Z_BIN).astype(int); wm = w[m]; rm = ref[m]
    sich = [K for K in kanten if isinstance(K.get("kappa"), dict) and kappa_sicher(K["kappa"])]
    zeilen = {}
    for b in np.unique(ib):
        s = ib == b
        if s.sum() < MIN_PUNKTE or fotos_belegt(rm[s]) < MIN_FOTOS: continue
        zc = (b + 0.5) * Z_BIN; q25 = float(np.percentile(wm[s], 25)); med = float(np.median(wm[s]))
        if q25 < _profil_a(B["profil"], zc) + dmin or med > MAX_AUSLADUNG: continue
        veto = [K for K in sich if abs(float(K["z"]) - zc) <= 2 * Z_BIN
                and float(K["kappa"].get("d_wand", K["kappa"]["d"])) + KOPF_VETO_SIGMA * float(K["kappa"]["streuung"]) < med - dmin]
        if veto: continue
        zeilen[int(b)] = (med, q25, int(s.sum()), fotos_belegt(rm[s]))
    if not zeilen: return None
    if os.environ.get("OHNE_NASE_SICHT") != "1":                          # 17.12.2026 P-W-Rueckschritt: nach oben gewandte Flaeche nur, wenn eine Kamera sie sieht
        zeilen = _ohne_unsichtbare_oberseite(zeilen, ib, wm, rm, kam_z, dmin)
        if not zeilen: return None
    b_lo, b_hi = int(np.floor(float(B["z0"]) / Z_BIN)) - 1, int(np.floor(float(B["z1"]) / Z_BIN))
    gut = set(); bs = sorted(zeilen)
    for b in bs:                                                          # Laeufe zusammenhaengender Zeilen, die das Bauteil beruehren
        if b in gut: continue
        lauf = [b]
        while lauf[-1] + 1 in zeilen: lauf.append(lauf[-1] + 1)
        if lauf[-1] >= b_lo and lauf[0] <= b_hi and len(lauf) * Z_BIN >= dmin: gut.update(lauf)   # Lauf duenner als das Druckmass = keine eigene Stufe
    if not gut: return None
    alt_a, alt_z0 = float(B["ausladung"]), float(B["z0"])
    pts = {round(float(a), 3): float(b) for a, b in B["profil"]}
    for b in sorted(gut):
        med = zeilen[b][0]
        for zq in (round(b * Z_BIN, 3), round((b + 1) * Z_BIN, 3)): pts[zq] = max(pts.get(zq, 0.0), _profil_a(B["profil"], zq), med)
    pr = sorted(pts.items())
    pr = [p for p in pr if p[1] > 0 or p[0] in (pr[0][0], pr[-1][0])]   # alte Wandberuehrung (45-Grad-Fuss) liegt jetzt IM Profil
    B["profil"] = [[round(a, 3), round(b, 3)] for a, b in pr]
    B["z0"] = round(min(float(B["z0"]), pr[0][0]), 3); B["z1"] = round(max(float(B["z1"]), pr[-1][0]), 3)
    B["ausladung"] = round(max(b for _, b in pr), 3)
    zs = sorted(gut); n_f = max(zeilen[b][3] for b in zs)
    t = (f"Nase aus Sweep-Zeilen z {zs[0] * Z_BIN:.2f}-{(zs[-1] + 1) * Z_BIN:.2f} ({len(zs)} Zeilen, bis {n_f} Fotos, q25 >= Profil + {dmin:.3f}): "
         f"Ausladung {alt_a:.3f} -> {B['ausladung']:.3f} m, z0 {alt_z0:.2f} -> {B['z0']:.2f} (Zeilenkette hatte die Front zu einer Kante gemittelt)")
    B.setdefault("annahmen", []).append(t); B["nase_aus_zeilen"] = dict(zeilen=[[round(b * Z_BIN, 3)] + [round(v, 3) if isinstance(v, float) else v for v in zeilen[b]] for b in zs],
                                                                      ausladung_alt=alt_a, z0_alt=alt_z0)
    return t


# ------------------------------------------------------------------ 5. Balkenkoepfe
def _haufen(u, z, w, ref, m, zone, R, linien_z, g=0.2, kern=False):
    """Kompakte Kantenhaufen (Zellen >= 3 Punkte, zusammenhaengend) unter Maske m, ausserhalb der Ausschlusszonen und langer Linien.
    kern=True: Hoehe = 10..90-%-Bereich der Punkte (Haufen bis 2 x KOPF_MAX_H) - ohne Tiefenschwelle zieht die Sichtstrahl-Schmiere einen Kopf senkrecht in
    die Laenge (Sued 1122zd: Kopf 0,8 m, Haufen 1,6 m)."""
    from scipy import ndimage as ndi
    if m.sum() < 20: return []
    u0, z0 = zone[0], 0.0
    iu = ((u[m] - u0) / g).astype(int); iz = ((z[m] - z0) / g).astype(int)
    A = np.zeros((iu.max() + 2, iz.max() + 2)); np.add.at(A, (iu, iz), 1)
    lab, nl = ndi.label(A >= 3); H = []; um, zm, wm, rm = u[m], z[m], w[m], ref[m]
    for i, sl in enumerate(ndi.find_objects(lab)):
        ua, ub = u0 + sl[0].start * g, u0 + sl[0].stop * g; za, zb = z0 + sl[1].start * g, z0 + sl[1].stop * g
        mm = (um >= ua) & (um < ub) & (zm >= za) & (zm < zb); nf = fotos_belegt(rm[mm])
        if kern and mm.sum() >= 15 and zb - za <= 2 * KOPF_MAX_H:
            za, zb = (round(float(x), 2) for x in np.percentile(zm[mm], [10, 90])); mz = mm & (zm >= za - 1e-6) & (zm <= zb + 1e-6)
            if mz.sum() >= 15: ua, ub = (round(float(x), 2) for x in np.percentile(um[mz], [10, 90]))
            mm = mz & (um >= ua - 1e-6) & (um <= ub + 1e-6); nf = fotos_belegt(rm[mm])
        if ub - ua > KOPF_MAX_B or zb - za > KOPF_MAX_H or nf < MIN_FOTOS or mm.sum() < 15: continue
        zc = 0.5 * (za + zb)
        if in_zone(ua, ub, zc, R, koepfe=True) or any(abs(zc - lz) <= 0.5 * (zb - za) + 0.1 for lz in linien_z): continue
        g_ = SICHT_RING_M; ns = fotos_belegt(ref[(u >= ua - g_) & (u < ub + g_) & (z >= za - g_) & (z < zb + g_)])   # Fotos, die die Stelle SEHEN (alle Tiefen)
        h = dict(u0=ua, u1=ub, z0=za, z1=zb, u=0.5 * (ua + ub), z=zc, fotos=nf, fotos_gesehen=max(ns, nf), punkte=int(mm.sum()), w_med=float(np.median(wm[mm])), aus="Sweep")
        if not GQ.gueltig(GQ.messung("linien_bauteile", n_fotos=nf, fotos_gesehen=h["fotos_gesehen"]))[0]:   # 06.12.2026 Fleck auto12051636#2: Sweep-MINDERHEIT
            h["verworfen"] = (f"Fotos uneinig: Kantenhaufen nur in {nf} von {h['fotos_gesehen']} Referenzfotos, die die Stelle sehen (< Mehrheit "
                              f"{GQ.MEHRHEIT_SEHEND:.0%}, gestalt_quelle.gueltig) - Sichtstrahl-Schmiere/Randhaufen, kein Bauteil")
        H.append(h)
    return H


def fenster_im_weg(h, R):
    """Loecher OHNE Tiefenmessung (ausschluss: tiefe_unbelegt), in deren Ausschlussrechteck die Mitte des Haufens h liegt -> Liste der Fensterkaesten."""
    return [r_[5]["fenster"] for r_ in R if len(r_) > 5 and isinstance(r_[5], dict) and r_[5].get("tiefe_unbelegt") and r_[5].get("fenster")
            and r_[0] <= h["u"] <= r_[1] and r_[2] <= h["z"] <= r_[3]]


def fenster_widerlegt(reihen):
    """Fensterkaesten, die ein GEBAUTER Balkenkopf (Reihen aus balkenkoepfe) per Parallaxe widerlegt -> linien_auto.json fassaden.<fid>.fenster_widerlegt
    (fassaden_kette.fenster_fuer_bau schneidet sie nicht als Loch). Doppelte (zwei Haufen eines Kopfes) einmal."""
    out = {}
    for r in reihen:
        for h in r.get("haufen", []):
            for f in h.get("fenster_widerlegt") or []: out.setdefault((round(f["u0"], 3), round(f["z0"], 3)), f)
    return list(out.values())


def einzel_belegt(h, dmin):
    """Einzelner Kopf (ohne Reihenpartner) ist nur gebaut, wenn die Parallaxe aus >= MIN_FOTOS Fotos ihn sicher vor dem Druckmass sieht (d - KOPF_VETO_SIGMA * Streuung >= dmin)."""
    p = h.get("parallaxe") or {}
    return p.get("fotos", 0) >= MIN_FOTOS and p.get("d") is not None and p["d"] - KOPF_VETO_SIGMA * p.get("streuung", 0.0) >= dmin


def loecher_umriss_pruefen(H, R, dmin, messen_umriss):
    """06.12.2026 (Sued-Konsolen: Parallaxe nicht messbar, jede Seite aus EIGENEN Fotos): jedes Loch OHNE Tiefenmessung (ausschluss tiefe_unbelegt) wird per
    Umriss-Messung (kopf_umriss auf dem Wandbild-Kasten) geprueft. Haufen darin: Tiefe aus kopf_tiefe_entscheiden(Parallaxe, Umriss) - einig/Ursache belegt ->
    Messwert (auch gegen ein frueheres Parallaxe-Veto), uneinig -> Befund + verworfen. Ohne Haufen: Umriss belegt (d - 2 sigma >= Druckmass) -> neuer Kopf im
    Kasten (aus 'Umriss'); sonst bleibt das Loch (Eintrag mit Grund). Haufen mit anderem Verwurf (Fotos uneinig, Groesse) werden nicht wiederbelebt."""
    for r_ in R:
        f = r_[5].get("fenster") if len(r_) > 5 and isinstance(r_[5], dict) and r_[5].get("tiefe_unbelegt") else None
        if not f: continue
        box = (float(f["u0"]), float(f["u1"]), float(f["z0"]), float(f["z1"]))
        drin = [h for h in H if f in fenster_im_weg(h, R) and (not h.get("verworfen") or str(h["verworfen"]).startswith("Parallaxe"))]
        U = messen_umriss(box) or dict(d=None, grund="keine Einzelfotos")
        uk = {k: U.get(k) for k in ("d", "streuung", "fotos", "plateau", "lesart", "box", "grund")}
        uk["zeit_je_foto"] = {j["foto"]: (j.get("zeit_quelle") or "") + (f" ({j['aus']})" if j.get("aus") else "") for j in U.get("je_foto") or []}
        if drin:
            for h in drin:
                e = kopf_tiefe_entscheiden(h.get("parallaxe"), U, dmin); h["umriss"] = uk
                if e and e.get("d") is not None:
                    if h.get("parallaxe"): h["parallaxe_vorlage"] = h["parallaxe"]
                    h["parallaxe"] = dict(d=e["d"], streuung=e["streuung"], fotos=e["fotos"], quelle=e["quelle"], grund=e["grund"]); h["tiefe_quelle"] = e["quelle"]
                    if str(h.get("verworfen", "")).startswith("Parallaxe") and e["quelle"] == "umriss": h.pop("verworfen")
                elif e and e.get("befund"): h["verworfen"] = e["befund"]
            continue
        if umriss_belegt(U, dmin):
            kb = U.get("box") or box                                       # 07.12.2026: Lage aus dem Umriss (ohne Schatten/Blickanteil), nicht der Wandbild-Kasten (enthaelt den Schatten)
            H.append(dict(u0=kb[0], u1=kb[1], z0=kb[2], z1=kb[3], u=0.5 * (kb[0] + kb[1]), z=0.5 * (kb[2] + kb[3]), fotos=int(U["fotos"]), kasten=list(box),
                          umriss_aus="Umriss-Ausgleich (Raender minus Blick-/Schattenanteil)" if U.get("box") else "Wandbild-Kasten",
                          fotos_gesehen=int(U["fotos"]), punkte=0, w_med=float(U["d"]), aus="Parallaxe", tiefe_quelle="umriss", umriss=uk,
                          parallaxe=dict(d=U["d"], streuung=U["streuung"], fotos=U["fotos"], quelle="umriss", grund="nur Umriss (kein Sweep-Haufen)")))
        else:
            H.append(dict(u0=box[0], u1=box[1], z0=box[2], z1=box[3], u=0.5 * (box[0] + box[1]), z=0.5 * (box[2] + box[3]), fotos=0, punkte=0, w_med=0.0, umriss=uk,
                          verworfen=f"Loch ohne Tiefenmessung bleibt: Umriss " + (f"d {U['d']:+.3f} +- {U.get('streuung', 0):.3f} belegt keinen Vorsprung" if U.get("d") is not None
                                                                                   else f"nicht messbar ({U.get('grund', '')})")))
    return H


def balkenkoepfe(u, z, w, ref, zone, R, zmin, zmax, linien_z, dmin, messen=None, messen_umriss=None):
    """Kompakte vorstehende Haufen -> Reihen (Liste dict(z0, z1, b, u [...], teilung, ausladung, fotos, aus)).
    messen(h) -> dict(d, streuung, fotos) oder None: Ausladung je Haufen aus der PARALLAXE der Einzelfotos (ausladung_parallaxe). 25.11.2026 (Kette 1122zd,
    Balkenkoepfe Sued u -3,0/+2,9 z 34,2-35,0: Form aus 16-20 Fotos, aber Sweep-Tiefe -0,2..+0,2 m verschmiert entlang der Sichtstrahlen -> nur einer kam ueber
    die Schwelle, Reihe braucht 2): kompakte, FREISTEHENDE Haufen ohne Tiefenschwelle werden Kandidaten; Kopf nur, wenn die Parallaxe eine Ausladung belegt."""
    thr = 2 * dmin; basis = (u > zone[0] + RAND_M) & (u < zone[1] - RAND_M) & (z > max(zmin, KOPF_Z_MIN)) & (z < zmax)      # unter KOPF_Z_MIN: Strassenmobiliar/Personen vor der Wand
    H = []; kand = []; alle = basis & (np.abs(w) <= MAX_AUSLADUNG)
    for h in _haufen(u, z, w, ref, basis & (w > thr), zone, R, linien_z):
        if h.get("verworfen"): H.append(h); continue                     # Fotos uneinig (Minderheit der sehenden Fotos) - mit Grund in die Verwurfsliste
        ib = alle & (u >= h["u0"]) & (u < h["u1"]) & (z >= h["z0"]) & (z < h["z1"])
        h["w_auswahl"] = h["w_med"]; h["w_med"] = float(np.median(w[ib]))    # NICHT zirkulaer (25.11.): Median ALLER Punkte im Haufen, nicht nur der ueber der Schwelle
        (H if h["w_med"] >= thr else kand).append(h)                     # (Sweep-Schmiere +-0,15 m gab sonst jedem flachen Fleck ~0,2 m Ausladung)
    if messen is not None:
        for h in H:
            if h.get("verworfen"): continue                              # Minderheits-Haufen: keine Parallaxe-Messung noetig
            p = messen(h)
            if p: h["parallaxe"] = p
            if p and p.get("fotos", 0) >= MIN_FOTOS and p["d"] + KOPF_VETO_SIGMA * p["streuung"] < dmin:      # 30.11.2026 Befund 12 (West z 4,3: zwei Wuerfel, Foto ein Stein):
                h["verworfen"] = (f"Parallaxe widerspricht dem Sweep: d {p['d']:+.3f} +- {p['streuung']:.3f} aus {p['fotos']} Fotos (+ {KOPF_VETO_SIGMA:.0f} Streuung < Druckmass {dmin:.3f}) "
                                  f"gegen Sweep {h['w_med']:+.3f} aus {h['fotos']} Fotos - steht in den Einzelfotos nicht vor")   # Sweep-Haufen aus wenigen Fotos, Parallaxe aus vielen: erfunden
            elif p and p.get("fotos", 0) >= MIN_FOTOS and p["d"] - p.get("streuung", 0.0) < dmin:     # 05.12.2026 (Fleck auto12051442#1, f01 z 35,4-35,8: Sweep-Reihe aus 3-4 Fotos,
                h["verworfen"] = (f"Parallaxe belegt keinen Vorsprung: d {p['d']:+.3f} +- {p.get('streuung', 0.0):.3f} aus {p['fotos']} Fotos (- 1 Streuung < Druckmass {dmin:.3f}) "
                                  f"- Sweep {h['w_med']:+.3f} aus {h['fotos']} Fotos allein reicht nicht")   # Parallaxe 0,16 +- 0,23): gleiche Regel wie Kandidaten ('Parallaxe unsicher' braucht d - Streuung >= Druckmass)

        for h in kand + _haufen(u, z, w, ref, alle, zone, R, linien_z, kern=True):
            if any(h["u0"] < x["u1"] and x["u0"] < h["u1"] and h["z0"] < x["z1"] and x["z0"] < h["z1"] for x in H): continue
            if h.get("verworfen"): H.append(h); continue                 # Fotos uneinig (s. _haufen)
            ring = basis & (u >= h["u0"] - 0.4) & (u < h["u1"] + 0.4) & (z >= h["z0"] - 0.4) & (z < h["z1"] + 0.4) & ~((u >= h["u0"]) & (u < h["u1"]) & (z >= h["z0"]) & (z < h["z1"]))
            if ring.sum() > h["punkte"]: continue                       # nicht freistehend (Quaderfeld, Fugennetz, Zifferring)
            p = messen(h)
            if p and p["d"] >= thr and p["streuung"] <= 0.5 * p["d"]: H.append(dict(h, w_med=p["d"], aus="Parallaxe", parallaxe=p))
            elif p and p["d"] - p["streuung"] >= dmin: H.append(dict(h, w_med=p["d"], aus="Parallaxe unsicher", parallaxe=p))   # steht belegt vor (1 sigma), Mass unsicher
            elif p is None: H.append(dict(h, aus="nur Form"))           # Form aus >= 3 Fotos, Tiefe nicht messbar (Einzelfotos decken die Stelle nicht) - nur als Reihenpartner
    if messen_umriss is not None: H = loecher_umriss_pruefen(H, R, dmin, messen_umriss)   # 06.12.2026: Loch ohne Tiefenmessung -> eigene Umriss-Messung je Seite
    for h in H:                                                           # VORSPRUNG SCHLAEGT LOCH (05.12.2026, Fleck auto12051442#1: dunkle vorstehende Konsolen als
        fe = [] if h.get("verworfen") else fenster_im_weg(h, R)           # 'Fenster' mit Tiefe ANNAHME erkannt, deren Rechteck loeschte die echten Koepfe)
        if not fe: continue
        if einzel_belegt(h, dmin):
            p = h["parallaxe"]
            h["fenster_widerlegt"] = [dict(f, grund=f"Balkenkopf u {h['u']:.2f} z {h['z0']:.2f}-{h['z1']:.2f} steht vor: {h.get('tiefe_quelle', 'parallaxe').capitalize()} d {p['d']:+.3f} +- {p.get('streuung', 0.0):.3f} "
                                                   f"aus {p['fotos']} Fotos (- {KOPF_VETO_SIGMA:.0f} Streuung >= Druckmass {dmin:.3f}); Loch hatte nur ANGENOMMENE Tiefe") for f in fe]
            if len(fe) == 1:                                              # 06.12.2026: UMRISS aus dem Wandbild (der widerlegte 'Loch'-Kasten = dunkle Stirnflaeche des Kopfes,
                f = fe[0]                                                 # f00 u -2,89..-2,57 z 34,30-34,81, Einzelfotos 34,30-34,80) statt Sweep-Haufen (34,2-35,3, Sichtstrahl-Schmiere)
                h["haufen_box"] = [round(h[k], 3) for k in ("u0", "u1", "z0", "z1")]
                h.update(u0=float(f["u0"]), u1=float(f["u1"]), z0=float(f["z0"]), z1=float(f["z1"]), u=0.5 * (f["u0"] + f["u1"]), z=0.5 * (f["z0"] + f["z1"]),
                         umriss_aus="Wandbild-Zone (fenster_auto, dunkle Stirnflaeche) - Sweep-Haufen nur Lage")
            h["w_sweep"] = h["w_med"]; h["w_med"] = float(p["d"]); h["aus"] = "Parallaxe"; h.setdefault("tiefe_quelle", "parallaxe")   # Tiefe = die Messung, die das Loch widerlegt
            kb = (h.get("umriss") or {}).get("box")
            if h.get("tiefe_quelle") == "umriss" and kb:                  # 07.12.2026: Lage aus dem Umriss-Ausgleich (Kasten enthielt den Schatten)
                h["haufen_box"] = h.get("haufen_box") or [round(h[k], 3) for k in ("u0", "u1", "z0", "z1")]
                h.update(u0=kb[0], u1=kb[1], z0=kb[2], z1=kb[3], u=0.5 * (kb[0] + kb[1]), z=0.5 * (kb[2] + kb[3]), umriss_aus="Umriss-Ausgleich (Raender minus Blick-/Schattenanteil)")
            for f_ in h.get("fenster_widerlegt") or []:                    # Grund mit der GEBAUTEN Lage (nicht dem Sweep-Haufen vor der Umriss-Lage)
                f_["grund"] = f"Balkenkopf u {h['u']:.2f} z {h['z0']:.2f}-{h['z1']:.2f} steht vor: " + f_["grund"].split(" steht vor: ", 1)[-1]
            h["haufen_box"] = h.get("haufen_box") or [round(h[k], 3) for k in ("u0", "u1", "z0", "z1")]
        else:
            h["verworfen"] = (f"Haufen im Loch ohne Tiefenmessung (Fenster u {fe[0]['u0']:.2f}..{fe[0]['u1']:.2f} z {fe[0]['z0']:.2f}-{fe[0]['z1']:.2f}) und ohne "
                              f"Mehrfoto-Parallaxe-Beleg - weder Kopf noch Widerlegung des Lochs")
    if not [h for h in H if not h.get("verworfen")]: return [], H
    reihen = []; verw_einzel = []; frei = sorted([h for h in H if not h.get("verworfen")], key=lambda h: h["z"])
    while frei:
        h = frei.pop(0); r = [h]
        for x in list(frei):
            if abs(x["z"] - h["z"]) <= KOPF_DZ: r.append(x); frei.remove(x)
        r.sort(key=lambda x: x["u"]); vb = [r[0]]                       # Haufen mit Luecke < eigener Breite = EIN Koerper (zwei Kantenhaelften eines Kopfes)
        for x in r[1:]:
            y = vb[-1]
            if x["u0"] - y["u1"] <= min(x["u1"] - x["u0"], y["u1"] - y["u0"]) + 1e-6:
                vb[-1] = dict(y, u0=y["u0"], u1=max(y["u1"], x["u1"]), z0=min(y["z0"], x["z0"]), z1=max(y["z1"], x["z1"]), fotos=max(y["fotos"], x["fotos"]),
                              fotos_gesehen=max(y.get("fotos_gesehen", 0), x.get("fotos_gesehen", 0)), punkte=y["punkte"] + x["punkte"], w_med=0.5 * (y["w_med"] + x["w_med"])); vb[-1]["u"] = 0.5 * (vb[-1]["u0"] + vb[-1]["u1"])
                if x.get("fenster_widerlegt"): vb[-1]["fenster_widerlegt"] = list(y.get("fenster_widerlegt") or []) + list(x["fenster_widerlegt"])
            else: vb.append(x)
        b_med = float(np.median([x["u1"] - x["u0"] for x in vb]))
        r = [x for x in vb if 0.5 <= (x["u1"] - x["u0"]) / b_med <= 2.0 and x["u1"] - x["u0"] <= KOPF_MAX_B]
        for x in vb:                                                      # 06.12.2026 nie still: Groessen-Ausreisser der Reihe mit Grund
            if not any(x is y for y in r): x["verworfen"] = f"Groesse {x['u1'] - x['u0']:.2f} m passt nicht zur Reihe (Median {b_med:.2f} m, 0,5..2 x)"; verw_einzel.append(x)
        gem = [x["w_med"] for x in r if x.get("aus", "Sweep") in ("Sweep", "Parallaxe")]
        uns = [x["w_med"] for x in r if x.get("aus") == "Parallaxe unsicher"]
        wert, herk = (float(np.median(gem)), "den gemessenen Koepfen") if gem else ((float(np.median(uns)), "den unsicher gemessenen Koepfen") if uns else (None, ""))
        for x in r:                                                       # Mass unsicher/fehlt: Ausladung derselben Reihe (ANNAHME, Nachbarmass desselben Bauteils, Nutzerentscheid 24.11.)
            if x.get("aus") in ("Parallaxe unsicher", "nur Form") and wert is not None and not (x.get("aus") == "Parallaxe unsicher" and not gem):
                eig = (f"eigene Parallaxe {x['w_med']:.2f} +- {x['parallaxe']['streuung']:.2f} aus {x['parallaxe']['fotos']} Fotos: steht vor, Mass unsicher" if x.get("aus") == "Parallaxe unsicher"
                       else f"Form aus {x['fotos']} Fotos, Tiefe in den Einzelfotos nicht messbar")
                x["annahme"] = f"ANNAHME Ausladung {wert:.2f} von {herk} der Reihe ({eig})"; x["w_med"] = wert
            elif x.get("aus") == "Parallaxe unsicher": x["annahme"] = f"ANNAHME Ausladung {x['w_med']:.2f} = eigene Parallaxe +- {x['parallaxe']['streuung']:.2f} aus {x['parallaxe']['fotos']} Fotos (unsicher)"
        for x in r:
            if x.get("aus") == "nur Form" and wert is None: x["verworfen"] = "nur Form (Tiefe nicht messbar) und kein gemessener Reihenpartner - Ausladung unbelegt"; verw_einzel.append(x)
        r = [x for x in r if x.get("aus") != "nur Form" or wert is not None]
        if len(r) == 1 and einzel_veto_ortho(r[0], dmin):           # 05.12.2026 (1204j f03 u 6,0 z 8,0): steht vor der Fotoflaeche nicht vor
            r[0]["verworfen"] = einzel_veto_ortho(r[0], dmin); verw_einzel.append(r[0]); continue
        if len(r) == 1 and einzel_belegt(r[0], dmin):                # 30.11.2026 Befund 12 (West z 4,3: ein echter Stein): EINZELNER Kopf nur mit Mehrfoto-Parallaxe
            x = r[0]; x["w_med"] = x["parallaxe"]["d"]; x["aus"] = "Parallaxe"   # (Lage aus dem Haufen, Ausladung = Parallaxe, nicht der Sweep-Median)
        if not (len(r) >= 2 or (len(r) == 1 and r[0].get("aus") == "Parallaxe" and einzel_belegt(r[0], dmin))):   # 06.12.2026 nie still (Fleck auto12051636#2:
            for x in r:                                                   # Kopf u -3,05 verschwand ohne Eintrag in linien_auto.json verworfen)
                p_ = x.get("parallaxe") or {}
                x["verworfen"] = ("Einzelkopf ohne Reihenpartner und ohne sichere Mehrfoto-Parallaxe (" + (f"d {p_['d']:+.3f} +- {p_.get('streuung', 0.0):.3f} aus {p_.get('fotos')} Fotos, "
                                  f"- {KOPF_VETO_SIGMA:.0f} Streuung < Druckmass {dmin:.3f}" if p_.get("d") is not None else "Parallaxe nicht messbar") + ")")
                verw_einzel.append(x)
            continue
        if True:
            r.sort(key=lambda x: x["u"]); us = [round(x["u"], 2) for x in r]
            reihen.append(dict(typ="balkenkopf_reihe", n=len(r), u=us, teilung=[round(b - a, 2) for a, b in zip(us, us[1:])],
                               b=round(float(np.median([x["u1"] - x["u0"] for x in r])), 2), z0=round(float(np.median([x["z0"] for x in r])), 2),
                               z1=round(float(np.median([x["z1"] for x in r])), 2), ausladung=round(float(np.median([x["w_med"] for x in r])), 3),
                               ausladung_aus=("Sweep-Median der Haufen (Kantenpunkte aus >= 3 Fotos)" if all(x.get("aus", "Sweep") == "Sweep" for x in r) else
                                              "Median je Kopf: " + ", ".join(f"u {x['u']:.2f} {(x.get('tiefe_quelle') or x.get('aus', 'Sweep')).capitalize()} {x['w_med']:.2f}" for x in r) + " (Parallaxe = Versatz in den Einzelfotos gegen die Blickrichtung; Umriss = Kopf + Seitenflaeche + Schlagschatten je Foto)"),
                               fotos=min(x["fotos"] for x in r), fotos_gesehen=int(min(r, key=lambda x: x["fotos"]).get("fotos_gesehen") or min(x["fotos"] for x in r)),
                               haufen=r))   # fotos_gesehen gehoert zum Kopf mit den wenigsten Fotos (Paar n_fotos/fotos_gesehen fuer gestalt_quelle.gueltig)
            if any(x.get("annahme") for x in r): reihen[-1]["ausladung_aus"] += "; " + "; ".join(x["annahme"] for x in r if x.get("annahme"))
    alle_r = reihen; reihen = einzel_stapel_verwerfen(reihen); vor_ = list(H)
    for x in [x for r in alle_r for x in r["haufen"]] + verw_einzel:          # zusammengelegte Haufen (neue dicts) mit Grund auch in die Verwurfsliste
        if x.get("verworfen") and not any(x is y for y in vor_): H.append(x)
    return reihen, H


def einzel_veto_ortho(h, dmin):
    """Grund (str) bzw. None: Einzelkopf, dessen Parallaxe GEGEN DIE FOTOFLAECHE (d_ortho, >= MIN_FOTOS Fotos) unter dem Druckmass liegt, steht in den Fotos nicht vor -
    seine Ausladung d kaeme nur aus Fotoflaeche minus Wandebene (Wandwoelbung/Relief, das die Wand schon baut). 05.12.2026 (rot_inventar 1204j, f03 u 6,0 z 8,0:
    d_ortho -0,015 aus 21 Fotos, d 0,089). Ohne d_ortho (keine Messung) kein Veto."""
    p = h.get("parallaxe") or {}
    if p.get("d_ortho") is None or p.get("fotos", 0) < MIN_FOTOS or p["d_ortho"] >= dmin: return None
    return (f"Einzelkopf steht vor der Fotoflaeche nicht vor: Parallaxe d_ortho {p['d_ortho']:+.3f} aus {p['fotos']} Fotos < Druckmass {dmin:.3f} "
            f"(Ausladung {p.get('d', 0):+.3f} nur aus Fotoflaeche minus Wandebene)")


def einzel_stapel_verwerfen(reihen, dz_max=KOPF_MAX_H):
    """Einzelkoepfe (Reihe n 1), die SENKRECHT an derselben Stelle u gestapelt sind (u-Ueberlappung >= halbe Breite, senkrechte Luecke <= dz_max), sind keine
    Balkenkoepfe: ein Balkenkopf ist Glied einer WAAGERECHTEN Reihe; ein Stapel ist eine senkrechte Struktur (Eckquader/Ortsteine, Lisene, Sichtstrahl-Schmiere).
    05.12.2026 (rot_inventar 1204j, f01 u 4,05-4,45 z 28,8-31,2: drei Einzelkoepfe uebereinander auf den Ortsteinen, Foto: keine Koepfe). Reihen mit n >= 2 bleiben.
    Markiert die Haufen mit 'verworfen' (landet in linien_auto.json verworfen) und liefert die uebrigen Reihen."""
    E = [r for r in reihen if r["n"] == 1]; weg = set()
    for i, a in enumerate(E):
        for b in E[i + 1:]:
            ov = min(a["u"][0] + 0.5 * a["b"], b["u"][0] + 0.5 * b["b"]) - max(a["u"][0] - 0.5 * a["b"], b["u"][0] - 0.5 * b["b"])
            luecke = max(a["z0"], b["z0"]) - min(a["z1"], b["z1"])
            if ov >= 0.5 * min(a["b"], b["b"]) and luecke <= dz_max: weg.update((id(a), id(b)))
    for r in E:
        if id(r) not in weg: continue
        n_st = sum(1 for x in E if id(x) in weg and abs(x["u"][0] - r["u"][0]) <= max(x["b"], r["b"]))
        for h in r["haufen"]:
            h["verworfen"] = (f"Einzelkopf senkrecht gestapelt: {n_st} Einzelkoepfe uebereinander an u {r['u'][0]:.2f} (Luecke <= {dz_max:.1f} m) = senkrechte Struktur "
                              f"(Eckquader/Lisene), keine waagerechte Balkenkopf-Reihe")
    return [r for r in reihen if id(r) not in weg]


# ------------------------------------------------------------------ 6. fehlende Kanten
def haufen_zuordnen(haufen, F, u0, u1, z0, z1, rand=0.5):
    o, d, n = (np.asarray(F[k], float) for k in ("o", "d", "n")); out = []
    for h in haufen or []:
        c = np.asarray(h["mitte"], float); hu = float((c[:2] - o) @ d); hw = float((c[:2] - o) @ n)
        if abs(hw) <= 2.5 and u0 - rand <= hu <= u1 + rand and z0 - rand <= c[2] <= z1 + rand: out.append(dict(h, u=round(hu, 2)))
    return out


# ------------------------------------------------------------------ Bild
def bild(pfad, tafeln):
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    if not tafeln: return
    fig, ax = plt.subplots(1, 2 * len(tafeln), figsize=(7 * len(tafeln), 14), gridspec_kw=dict(width_ratios=[3, 1.4] * len(tafeln)))
    ax = np.atleast_1d(ax)
    for k, T in enumerate(tafeln):
        a = ax[2 * k]; b = ax[2 * k + 1]
        if T.get("bild") is not None:
            ur, zr, c = T["rast"]; a.imshow(T["bild"], cmap="gray", extent=[ur, ur + T["bild"].shape[1] * c, zr - T["bild"].shape[0] * c, zr])
        for K in T["kanten"]:
            col = {"vor": "lime", "flach": "orange", "unbestimmt": "magenta"}.get(K.get("zustand"), "gray") if not K.get("aus") else "gray"
            a.plot([K["u0"], K["u1"]], [K["z"], K["z"]], color=col, lw=1.5 if col != "gray" else 0.8)
        for B in T["bauteile"]:
            a.add_patch(plt.Rectangle((B["u0"], B["z0"]), B["u1"] - B["u0"], max(B["z1"] - B["z0"], 0.05), fill=False, ec="cyan", lw=2))
            a.text(B["u0"], B["z1"] + 0.15, f"{B['typ']} {B['z0']:.2f}-{B['z1']:.2f} a {B['ausladung']:.2f}", color="cyan", fontsize=8, backgroundcolor="black")
        for Rr in T["koepfe"]:
            for x in Rr["haufen"]: a.add_patch(plt.Rectangle((x["u0"], x["z0"]), x["u1"] - x["u0"], x["z1"] - x["z0"], fill=False, ec="red", lw=2))
        a.set_title(f"{T['fid']}: Wandbild + Kanten (gruen vor, orange flach, grau ausgeschl.), cyan Bauteil, rot Balkenkopf", fontsize=8); a.set_xlabel("u (m)"); a.set_ylabel("z (m)")
        b.scatter(T["w"], T["z"], s=0.2, c="k", alpha=0.15); b.axvline(0, color="b", lw=0.8)
        for B in T["bauteile"]: b.plot([p[1] for p in B["profil"]], [p[0] for p in B["profil"]], "c-o", ms=3)
        b.set_xlim(-0.6, 1.0); b.set_ylim(a.get_ylim()); b.set_title("w_rel ueber z (Sweep) + Profil", fontsize=8); b.grid(alpha=0.3)
    fig.tight_layout(); fig.savefig(pfad, dpi=60); plt.close(fig)


# ------------------------------------------------------------------ Hauptablauf
def lade(p):
    try: return json.load(open(p)) if p and os.path.exists(p) else None
    except Exception: return None


# ------------------------------------------------------------------ Bestandsschutz (30.11.2026, Kette 1130b: 3 Baender des besten Stands 1129a still verworfen)
BESTAND_DZ = Z_BIN      # Kante (eine Hoehe) als Kasten z +- eine Hoehenzeile fuer die Zuordnung zum Bestandsbauteil (bauteil_bestand_waechter._linie_wert)
WEICH_KAPPE = "nicht unter den"   # Rangfolge MAX_KANTEN (nur Rechenzeit, keine Formmessung) - weich


def _zone_bei(r_, z):
    """Ausschlussrechteck/-kreis r_ auf Hoehe z -> (u_a, u_b) oder None (wie in_zone)."""
    a, b, c, d_ = r_[:4]
    kr = (r_[5] if len(r_) > 5 and isinstance(r_[5], dict) else {}).get("kreis")
    if kr:
        dz = z - kr[1]
        if abs(dz) >= kr[2]: return None
        h = float(np.sqrt(kr[2] ** 2 - dz * dz)); return kr[0] - h, kr[0] + h
    return (a, b) if c <= z <= d_ else None


def kante_ausserhalb(K, u, z, w, ref, R, zone):
    """Teil der Kante K ausserhalb ALLER Ausschlusszonen (Punkte K['idx']) als eigene Kante, laengster Lauf wie kanten_finden (U_ZELLE, LUECKE_M,
    >= RUN_MIN_M, >= MIN_PUNKTE) - oder None. Gestalt = dieselben Fotokanten-Punkte, nur beschnitten."""
    idx = np.asarray(K.get("idx", []), int)
    if len(idx) < MIN_PUNKTE: return None
    uu = u[idx]; frei = np.ones(len(idx), bool)
    for r_ in R:
        ab = _zone_bei(r_, K["z"])
        if ab: frei &= ~((uu >= ab[0]) & (uu <= ab[1]))
    if frei.sum() < MIN_PUNKTE: return None
    iu = np.floor((uu - zone[0] + RAND_M) / U_ZELLE).astype(int); zc, cnt = np.unique(iu[frei], return_counts=True); zc = zc[cnt >= MIN_PKT_ZELLE]
    best = max(laeufe(list(zc), int(round(LUECKE_M / U_ZELLE))), key=lambda ab: ab[1] - ab[0], default=None)
    if best is None or (best[1] - best[0] + 1) * U_ZELLE < RUN_MIN_M: return None
    ua, ub = zone[0] - RAND_M + best[0] * U_ZELLE, zone[0] - RAND_M + (best[1] + 1) * U_ZELLE
    j = idx[frei & (uu >= ua) & (uu <= ub)]
    if len(j) < MIN_PUNKTE: return None
    ww = w[j]
    ua, ub = max(ua, float(u[j].min())), min(ub, float(u[j].max()))   # Schnittkante = letzte Fotokante vor der Zone, nicht die Zellgrenze
    return dict(z=round(float(np.mean(z[j])), 3), u0=round(float(max(ua, zone[0])), 2), u1=round(float(min(ub, zone[1])), 2), punkte=int(len(j)), fotos=fotos_belegt(ref[j]),
                w_med=round(float(np.median(ww)), 3), w_q25=round(float(np.percentile(ww, 25)), 3), w_q75=round(float(np.percentile(ww, 75)), 3), idx=j)


def zonen_beschnitt(kand, u, z, w, ref, R, zone):
    """06.12.2026 KET103 (Sued f01 'Verdachung' z 9,63-9,84 u 0,45..5,95 a 0,14 bzw. vor dem Ortstein-Fix z 9,88-10,55 a 0,19; Foto: gemaltes Drachenbild +
    Ortstein-Pfeiler, keine Leiste; Beweis bestand/beweis_verdachung_f01_z96_phantom_1206.jpg). KLASSE: eine Kante, die eine Ausschlusszone nur TEILWEISE
    (< 50 %, in_zone laesst sie durch) quert, wurde mit IHRER GANZEN LAENGE gemessen - Sweep-Tiefe und kappa mischten die Zone hinein. In der Zone baut eine
    andere Stufe, und dort steht die Flaeche selbst vor (Ortstein-Buckel/Pfeiler: Lagerfugen mit eigener Parallaxe, Sweep 0,17-0,26); auf dem freien Teil lag
    nur Malerei (Sweep +0,06, Durchgang 0,36). So bekam eine Malerei-/Fugenkante die Ausladung des Pfeilers.
    FIX (Bestaetigung, kein Neubau): je solcher Kante ein SCHATTEN K['_frei'] = nur der Teil ausserhalb aller Zonen (kante_ausserhalb, wie der Bestandsschutz),
    mit eigener Sweep-Tiefe, kappa und Durchgang. zonen_bestaetigen: eine 'vor'-Kante bleibt nur 'vor', wenn ihr freier Teil allein auch 'vor' ist - sonst gilt
    dessen Urteil ('flach'/'unterbrochen') bzw. 'zone' (Ausladung nur in der fremden Zone messbar: kein Linien-Bauteil, keine Uebertragung). Alle anderen Kanten
    und bestaetigte Kanten bleiben unveraendert (Laenge, Masse) - ein Gesims ueber den Ortsteinen bleibt, ein kuerzerer Ausschnitt schafft nie ein Bauteil
    (Probe 06.12.: freier Teil allein haette f00 z 5,81 am Bogenansatz gebaut, am 29.11. per Foto widerlegt). -> Liste der Schatten (fuer kappa)."""
    if u is None or not R: return []
    sch = []
    for K in kand:
        idx = np.asarray(K.get("idx", []), int)
        if K.get("bestand_schutz") or not len(idx): continue
        uu = u[idx]; drin = np.zeros(len(uu), bool); gr = set()
        for r_ in R:
            ab = _zone_bei(r_, K["z"])
            if not ab: continue
            m_ = (uu >= ab[0]) & (uu <= ab[1])
            if m_.any(): drin |= m_; gr.add(r_[4])
        if not drin.any(): continue
        K2 = kante_ausserhalb(K, u, z, w, ref, R, zone)
        K["zonen_beschnitt"] = dict(zonen=sorted(gr), anteil_in_zone=round(float(drin.mean()), 3), frei=None if K2 is None else [K2["u0"], K2["u1"]])
        if K2 is not None and K2["fotos"] >= MIN_FOTOS: K["_frei"] = K2; sch.append(K2)
    return sch


def zonen_bestaetigen(kand):
    """Nach ausladung_entscheiden (Kanten UND Schatten): 'vor' nur, wenn der freie Teil es allein bestaetigt (zonen_beschnitt)."""
    for K in kand:
        zb = K.get("zonen_beschnitt"); F = K.pop("_frei", None)
        if not zb: continue
        if F is not None: zb["frei_urteil"] = dict(zustand=F.get("zustand"), ausladung=F.get("ausladung"), ausladung_aus=F.get("ausladung_aus"), punkte=F["punkte"], fotos=F["fotos"],
                                                   w_med=F["w_med"], kappa=F.get("kappa"), durchgang=F.get("durchgang"))
        if K.get("zustand") != "vor" or (F is not None and F.get("zustand") == "vor"): continue
        zb["ganz_urteil"] = dict(zustand=K["zustand"], ausladung=K.get("ausladung"), ausladung_aus=K.get("ausladung_aus"))
        frei_txt = "nicht messbar (< RUN_MIN_M / MIN_PUNKTE / MIN_FOTOS)" if F is None else f"u {F['u0']:.2f}..{F['u1']:.2f}: {F.get('ausladung_aus')}"
        if F is not None and F.get("zustand") in ("flach", "unterbrochen"): neu_z, neu_a = F["zustand"], F.get("ausladung")
        else: neu_z, neu_a = "zone", None
        K.update(zustand=neu_z, ausladung=neu_a, ausladung_aus=(f"Ausladung nur mit Ausschlusszone ({'; '.join(zb['zonen'])}, {zb['anteil_in_zone']:.0%} der Punkte): "
                 f"ganze Kante {zb['ganz_urteil']['ausladung_aus']}, freier Teil {frei_txt} - KET103, kein Linien-Bauteil"))


def kanten_auswahl(roh, R, fid, bestand=(), rp=(), u=None, z=None, w=None, ref=None, zone=None):
    """Kandidaten fuer Ausladung/Profil: die MAX_KANTEN staerksten nicht ausgeschlossenen Kanten. BESTANDSSCHUTZ (tools/bestandsschutz.py, gleiche Mechanik
    wie schlitze_wandbild): eine Kante, die nur eine WEICHE Regel verwirft - Rangfolge (WEICH_KAPPE) oder >= 50 % in einer Ausschlusszone (Teil ausserhalb
    bleibt Fotokante) - und auf einem Linien-Bauteil des besten Stands liegt (Zuordnung bauteil_bestand_waechter._linie_wert), wird nicht still verworfen:
    sie laeuft durch Ausladung/Profil DIESES Laufs (Bestand ist nie Mass oder Form; 'unbestimmt' bleibt unbestimmt). Verwurf nur, wenn die Rueckprojektion
    am Bestandsmodell das Bestandsbauteil 'erfunden' misst. Bestandsbauteile mit 'annahme' (uebertragen) schuetzen nicht. Harte Regeln (Fotos < MIN_FOTOS, z-Grenzen, zu kurz, Wandrand) bleiben hart.
    -> (kand, geschuetzt). Setzt K['aus'] (Grund) bzw. K['bestand_schutz'] (uebergangen, bestand, rueckprojektion)."""
    import bestandsschutz as BS, bauteil_bestand_waechter as BW
    kand = sorted([K for K in roh if not K.get("aus")], key=lambda k: -k["punkte"])[:MAX_KANTEN]
    for K in roh:
        if not K.get("aus") and K not in kand: K["aus"] = f"{WEICH_KAPPE} {MAX_KANTEN} staerksten"
    bestand = [b for b in bestand if not b.get("annahme")]             # nur GEMESSENE Bestandsbauteile: eine uebertragene Ausladung (ANNAHME) war hier nie Fotokante
    if not bestand: return kand, []                                       # (Nullkontrolle 1129a: f00 Gesims 'uebertragen von f01' zog sonst eine Zusatzkante ins Profil)
    gr_R = {r_[4] for r_ in R}; geschuetzt = []; neu = []
    for K in roh:
        g = K.get("aus") or ""
        kappe = g.startswith(WEICH_KAPPE); zone_ = g in gr_R
        if not (kappe or zone_): continue
        bs = BS.schutz(dict(u0=K["u0"], u1=K["u1"], z0=K["z"] - BESTAND_DZ, z1=K["z"] + BESTAND_DZ), fid, bestand, rp, 1e-9, passt=BW._linie_wert,
                       art=lambda b: str(b.get("familie", "")).split("_", 1)[-1])
        if not bs: continue
        if bs["erfunden"]: K["aus"] = g + f" [Bestandsschutz greift nicht: Rueckprojektion am Bestand {bs['rueckprojektion']}]"; continue
        bs = dict(bs, uebergangen=g)
        if kappe: K["aus"] = None; K["bestand_schutz"] = bs; kand.append(K); geschuetzt.append(K); continue
        K2 = kante_ausserhalb(K, u, z, w, ref, R, zone) if u is not None else None
        if K2 is None or K2["fotos"] < MIN_FOTOS or in_zone(K2["u0"], K2["u1"], K2["z"], R):
            K["aus"] = g + " [Bestandsschutz: Teil ausserhalb der Zone zu kurz/zu wenig Fotos]"; continue
        K["aus"] = g + f" [Bestandsschutz: Teil u {K2['u0']:.2f}..{K2['u1']:.2f} ausserhalb als eigene Kante]"
        K2["bestand_schutz"] = bs; neu.append(K2); kand.append(K2); geschuetzt.append(K2)
    roh.extend(neu)
    for K in geschuetzt:
        print(f"{fid} BESTANDSSCHUTZ Kante z {K['z']:.2f} u {K['u0']:.2f}..{K['u1']:.2f}: Detektor verwarf ({K['bestand_schutz']['uebergangen']}), Bestand hat "
              f"z {K['bestand_schutz']['bestand']['z0']:.2f}-{K['bestand_schutz']['bestand']['z1']:.2f}; Rueckprojektion {K['bestand_schutz']['rueckprojektion']}", flush=True)
    return kand, geschuetzt


def bestand_nachwahl(kand, bestand, fid, breite, elemente, dmin, veto=None):
    """Zweiter Schritt des Bestandsschutzes (nach ausladung_entscheiden): geschuetzte Kanten zaehlen NUR fuer ein Bestandsbauteil, das ohne sie VERLOREN waere
    (kein Bauteil dieses Laufs, gleich welcher Art, liegt darauf - bauteil_bestand_waechter._linie_wert). Ist es schon gebaut, bleibt die geschuetzte Kante
    draussen (Nullkontrolle 1129a: sonst formten zusaetzliche Kanten vorhandene Profile um - Bestand ist nie Form). -> Kandidatenliste fuer Profile/Uebertragung.
    veto(B) -> Grund|None: dieselben Vetos wie beim Bau (stufe_statt_band). 07.12.2026 TOR127: ohne das Sweep-Phantom z 27,307 blieb das Nord-Gesims nur aus
    z 27,694 -> Wandstufen-Veto -> ganzes Gesims weg, aber hier zaehlte es als 'gebaut' und die geschuetzte Kante z 27,47 (Foto-Band 27,48..27,66) blieb draussen.
    Ein verworfenes Bauteil ist kein Ersatz. OHNE_NACHWAHL_VETO=1 = alter Weg."""
    gs = [K for K in kand if K.get("bestand_schutz")]
    if not gs: return kand
    import bauteil_bestand_waechter as BW
    normal = [K for K in kand if not K.get("bestand_schutz")]
    B0 = [bauteil_aus_profil(P, breite, elemente, dmin) for P in profile_bilden([dict(K) for K in normal], dmin)]
    if veto is not None and os.environ.get("OHNE_NACHWAHL_VETO") != "1": B0 = [B for B in B0 if not veto(B)]
    schl = lambda d: tuple(round(float(d[x]), 3) for x in ("u0", "u1", "z0", "z1"))
    verloren = {schl(K["bestand_schutz"]["bestand"]) for K in gs if not any(BW._linie_wert(K["bestand_schutz"]["bestand"], B) > 0 for B in B0)}
    dazu = []
    for K in gs:
        if schl(K["bestand_schutz"]["bestand"]) in verloren: K["bestand_schutz"]["verloren_ohne"] = True; dazu.append(K)
        else: K["aus"] = K["bestand_schutz"]["uebergangen"] + " [Bestandsschutz nicht noetig: Bestandsbauteil ist aus anderen Kanten gebaut]"
    return normal + dazu


def wand_messen(e, F, fid, F_aud, fein, objekt, haufen, elemente, dmin, ohne_kappa=False, bestand=(), rp=(), fotos_dir=None):
    """Eine Wand: Kanten, Ausladung, Bauteile, Balkenkoepfe. Liefert (ergebnis-dict, tafel)."""
    Z = np.load(e["sweep"]); P = Z["P"].astype(float); ref = Z["ref"]; u, z, w = wand_rel(P, e)
    kam_z = kamera_hoehen(objekt, Z)                                    # 17.12.2026: Kamerahoehe je Foto (Sichtbarkeit nach oben gewandter Flaechen)
    im = in_wand(u, z, F.get("polys_uz"))                                # nur Punkte auf DIESER Wand (Treppenturm/Anbau davor = andere Flaeche)
    P, ref, u, z, w = P[im], ref[im], u[im], z[im], w[im]
    zone = e["zone"]; breite = zone[1] - zone[0]
    R, zmin, zmax = ausschluss(fid, F_aud, zone)
    roh = kanten_finden(u, z, w, ref, zone, dmin)
    for K in roh:
        if K["fotos"] < MIN_FOTOS: K["aus"] = f"nur {K['fotos']} Fotos"
        elif not zmin <= K["z"] <= zmax: K["aus"] = f"ausserhalb z {zmin:.1f}..{zmax:.1f} (Sockel/Traufe/Umgang: eigene Stufen)"
        elif K["u1"] - K["u0"] < RUN_MIN_M: K["aus"] = "zu kurz nach Zuschnitt"
        elif K["u1"] - K["u0"] < 2 * RUN_MIN_M and (K["u0"] <= zone[0] + RAND_M or K["u1"] >= zone[1] - RAND_M): K["aus"] = "kurz am Wandrand (Eckquader/Ortsteine, Lagerfuge)"
        else: K["aus"] = in_zone(K["u0"], K["u1"], K["z"], R)
    kand, _ = kanten_auswahl(roh, R, fid, bestand, rp, u, z, w, ref, zone)
    sch_ = zonen_beschnitt(kand, u, z, w, ref, R, zone) if os.environ.get("OHNE_ZONEN_BESCHNITT") != "1" else []   # KET103: freier Teil als Gegenprobe
    # (a) Einzelfoto-Orthos dieser Wand
    rast = None; fotos = []; versatz = 0.0
    FFj = lade(os.path.join(fein, "fassaden.json")) if fein else None
    FF = {x["id"]: x for x in (FFj or {}).get("fassaden", [])}
    ed = os.path.join(fein, f"ortho_{fid}_einzeln") if fein else ""
    if not ohne_kappa and fid in FF and os.path.isdir(ed) and kand:
        import cv2
        rs = FF[fid]["raster"]; rast = (rs["u0"], rs["z1"], rs["zelle"]); versatz = float((FF[fid].get("messflaeche") or {}).get("versatz", 0.0))
        namen = [os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(ed, "*.png")))]; C = kamera_zentren(objekt, namen)
        zlo = min(K["z"] for K in kand) - 0.5; zhi = max(K["z"] for K in kand) + 0.5
        i0, i1 = max(0, int((rast[1] - zhi) / rast[2])), int((rast[1] - zlo) / rast[2]); n_maske = 0
        for nm in namen:
            if nm not in C: continue
            g = cv2.imread(os.path.join(ed, nm + ".png"), cv2.IMREAD_GRAYSCALE)
            if g is None: continue
            G = np.zeros_like(g); G[i0:i1] = g[i0:i1]
            sm = stoer_im_ortho(objekt, nm, FF[fid], rast, g.shape, i0, i1, versatz)      # Stoerer (Baum, Leitung, Mensch) = kein Foto (0), wie fehlende Abdeckung
            if sm is not None: G[cv2.dilate(sm.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)] = 0; n_maske += 1
            fotos.append((nm, G, C[nm]))
        rp = os.path.join(fein, f"relief_{fid}.png"); rel = cv2.imread(rp, cv2.IMREAD_UNCHANGED) if os.path.exists(rp) else None
        print(f"{fid}: kappa ueber {len(fotos)} Einzelorthos, Stoermaske auf {n_maske}" + ("" if n_maske else " (KEINE Maske gefunden - Stoerer zaehlen mit)"), flush=True)
        ausladung_kappa(fotos, rast, kand, F, versatz, rel)
        if sch_: ausladung_kappa(fotos, rast, sch_, F, versatz, rel)       # KET103: freie Teile (eigener Aufruf: kappa_nachbar_pruefen nur unter Schatten)
        for K in kand + sch_:                                              # Ortho-Flaeche s gegen die geneigte Wandebene: kappa-d gilt ab s, Ausladung ab der Wand
            if "d" in (K.get("kappa") or {}): K["kappa"]["d_wand"] = round(K["kappa"]["d"] + K["ortho_s"] - ebene_w(e, 0.5 * (K["u0"] + K["u1"]), K["z"]), 3)
            fr_ = (K.get("kappa") or {}).get("fremd")                     # 07.12.2026 TOR127: Parallaxe der Nachbarkante im Fenster dieser Kante, gleiche Wandbezugs-Korrektur
            if isinstance(fr_, dict) and "d" in fr_: fr_["d_wand"] = round(fr_["d"] + K["ortho_s"] - ebene_w(e, 0.5 * (K["u0"] + K["u1"]), K["z"]), 3)
        u_lo, u_hi = zone[0], zone[1]
        if F.get("polys_uz") and not isinstance(F.get("polys_uz"), str):
            pu = np.concatenate([np.asarray(pg, float) for pg in F["polys_uz"] if len(pg) >= 3])[:, 0]; u_lo, u_hi = max(u_lo, float(pu.min())), min(u_hi, float(pu.max()))
        for K in kand:                                                     # Enden aus den Einzelfotos (Sweep duenn, wo die Kante zwischen gleich dunklen Steinen liegt);
            if K["u1"] - K["u0"] >= VERL_ANTEIL * breite: linie_verlaengern(K, fotos, rast, u_lo, u_hi)   # nur wandlange Linien (Probe 25.11.: ein 3-m-'Band' im Bruchstein West lief sonst Lagerfugen entlang)
    for K in kand + sch_: ausladung_entscheiden(K, dmin)
    zonen_bestaetigen(kand)
    kand = bestand_nachwahl(kand, bestand, fid, breite, elemente, dmin, veto=lambda B_: stufe_statt_band(B_, u, z, w, ref))   # TOR127: Veto wie beim Bau
    PR = profile_bilden(kand, dmin)
    bauteile = []; verworfen = []
    for Pp in PR:
        B = bauteil_aus_profil(Pp, breite, elemente, dmin)
        g_ = stufe_statt_band(B, u, z, w, ref)                             # 30.11.2026 Befund 10: Einzelkante ohne Ruecksprung darunter = Wandstufe, kein Band
        if g_: verworfen.append(dict(typ=B["typ"], u0=B["u0"], u1=B["u1"], z0=B["z0"], z1=B["z1"], ausladung=B["ausladung"], grund=g_)); print(f"{fid}: {B['typ']} z {B['z0']:.2f} u {B['u0']:.2f}..{B['u1']:.2f} VERWORFEN - {g_}", flush=True); continue
        n_ = nase_aus_zeilen(B, u, z, w, ref, kand + sch_, dmin, kam_z=kam_z)   # 17.12.2026 P-W: gemittelte Gesimsnase aus den Sweep-Zeilen nachmessen
        if n_: print(f"{fid}: {B['typ']} z {B['z0']:.2f}-{B['z1']:.2f} {n_}", flush=True)
        B["haufen"] = haufen_zuordnen(haufen, F, B["u0"], B["u1"], B["z0"], B["z1"])
        B["wand_w"] = round(ebene_w(e, 0.5 * (B["u0"] + B["u1"]), B["z0"]), 3)
        bs_ = [x["bestand_schutz"] for x in Pp["vor"] + Pp["anschluss"] if x.get("bestand_schutz")]
        if bs_: B["bestand_schutz"] = bs_                                 # Audit: Kante nur dank Bestandsschutz Kandidat (Form/Mass trotzdem aus diesem Lauf)
        bauteile.append(B)
    unbest = [K for K in kand if K["zustand"] == "unbestimmt"]
    for K in unbest: K["foto_zaehlung"] = fotos_je_kante(K, e, fotos, rast)   # KET105: erst zaehlen, dann (nur bei echtem Mangel) Fotoauftrag
    linien_z = [K["z"] for K in roh if not K.get("aus") and K.get("zustand") == "vor" and K["u1"] - K["u0"] >= 2 * RUN_MIN_M]   # nur lange Linien sperren Koepfe
    messen = None
    if not ohne_kappa and fid in FF and os.path.isdir(ed):                # (c) Parallaxe der Einzelfotos fuer kompakte Koepfe (volle Bilder, erst bei Bedarf geladen)
        import cv2
        rs = FF[fid]["raster"]; rast_k = (rs["u0"], rs["z1"], rs["zelle"]); vs_ = float((FF[fid].get("messflaeche") or {}).get("versatz", 0.0)); voll = []
        nam_ = [os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(ed, "*.png")))]; Ck = kamera_zentren(objekt, nam_)
        rp_ = os.path.join(fein, f"relief_{fid}.png"); rel_ = cv2.imread(rp_, cv2.IMREAD_UNCHANGED) if os.path.exists(rp_) else None
        zt_ = aufnahme_zeiten(objekt, [n for n in nam_ if n in Ck], fotos_dir)
        n_zt = sum(1 for v in zt_.values() if v is not None)
        print(f"{fid}: Aufnahmezeiten fuer {n_zt} von {len(zt_)} Einzelorthos (Kopf-Parallaxe je Sitzung" + ("" if n_zt else "; KEINE Zeit - Modell ohne Sitzungen") + ")", flush=True)
        def messen(h):
            if not voll:
                for nm in nam_:
                    g_ = cv2.imread(os.path.join(ed, nm + ".png"), cv2.IMREAD_GRAYSCALE) if nm in Ck else None
                    if g_ is not None: voll.append((nm, g_, Ck[nm]))
            s_ = flaeche_s(rel_, rast_k, h["u0"], h["u1"], h["z"], vs_)
            p = ausladung_parallaxe(voll, rast_k, F, s_, (h["u0"], h["u1"], h["z0"], h["z1"]), zeiten=zt_ if n_zt else None)
            if p and p.get("bezug") == "wandring": p["d_ortho"] = p["d"]; NCC_LOG.append((p["ncc_schwelle"], p["ncc_annahme"]))   # 06.12.: schon gegen die sichtbare Wand um den Kopf
            elif p: p["d_ortho"] = p["d"]; p["d"] = round(p["d"] + s_ - ebene_w(e, h["u"], h["z"]), 3); NCC_LOG.append((p["ncc_schwelle"], p["ncc_annahme"]))   # ab der Wand statt ab der Ortho-Flaeche
            return p
        sonne_ = None
        def messen_umriss(box):                                          # 06.12.2026: Umriss + Seitenflaeche + Schlagschatten je Foto (nur Fotos DIESER Wand)
            nonlocal sonne_
            if not voll:
                for nm in nam_:
                    g_ = cv2.imread(os.path.join(ed, nm + ".png"), cv2.IMREAD_GRAYSCALE) if nm in Ck else None
                    if g_ is not None: voll.append((nm, g_, Ck[nm]))
            if sonne_ is None: sonne_ = sonne_je_foto(objekt, [n for n, _, _ in voll], fotos_dir)
            s_ = flaeche_s(rel_, rast_k, box[0], box[1], 0.5 * (box[2] + box[3]), vs_)
            U = kopf_umriss(voll, rast_k, F, s_, box, sonne_, dmin)
            print(f"{fid}: Umriss-Messung Kasten u {box[0]:.2f}..{box[1]:.2f} z {box[2]:.2f}-{box[3]:.2f}: " + (f"d {U['d']:+.3f} +- {U['streuung']:.3f} aus {U['fotos']} "
                  f"Standpunkten, Plateau q {U['plateau']} ({', '.join(U.get('lesart') or [])}), Kopf-Lage {U.get('box')}" if U.get("d") is not None else f"kein Wert - {U.get('grund')}"), flush=True)
            for j in U.get("je_foto") or []:
                print(f"    {j['foto'][-28:]:28s} a {j['a']} k {j['k']} E {j['E']} {j.get('zeit_quelle') or ''} " + (j.get("aus") or "") + (f" Schatten unvollstaendig bei q {j['schatten_unvollstaendig']}" if j.get("schatten_unvollstaendig") else "") + " mass(q 0,45/0,65/0,85) "
                      + " ".join(str(j["mass"].get(str(q))) for q in (0.45, 0.65, 0.85)), flush=True)
            return U
    else: messen_umriss = None
    koepfe, H = balkenkoepfe(u, z, w, ref, zone, R, zmin, zmax, linien_z, dmin, messen, messen_umriss)
    kopf_h = [h for r in koepfe for h in r["haufen"]]                    # kurze 'Baender' auf einem Kopf = dessen Ober-/Unterkante (Test 24.11.), kein eigenes Bauteil
    bauteile = [B for B in bauteile if B["typ"] == "gesims" or not any(B["u0"] < h["u1"] and h["u0"] < B["u1"] and B["z0"] - 0.1 <= h["z1"] and h["z0"] <= B["z1"] + 0.1 for h in kopf_h)]
    for r in koepfe:
        r["wand_w"] = round(ebene_w(e, float(np.median(r["u"])), r["z0"]), 3); r["haufen_fehlend"] = haufen_zuordnen(haufen, F, min(r["u"]) - r["b"], max(r["u"]) + r["b"], r["z0"], r["z1"])
    tafel = dict(fid=fid, kanten=roh, bauteile=bauteile, koepfe=koepfe, w=w[::max(1, len(w) // 40000)], z=z[::max(1, len(w) // 40000)])
    og = os.path.join(os.path.dirname(fein) if fein else "", "fassade", f"ortho_{fid}.png")
    if FF.get(fid) and os.path.exists(og):
        import cv2
        gb = cv2.imread(og, cv2.IMREAD_GRAYSCALE); FG = {x["id"]: x for x in (lade(os.path.join(os.path.dirname(og), "fassaden.json")) or {}).get("fassaden", [])}
        if gb is not None and fid in FG: rr = FG[fid]["raster"]; tafel.update(bild=gb, rast=(rr["u0"], rr["z1"], rr["zelle"]))
    ohne = lambda K: {k: v for k, v in K.items() if k != "idx"}
    erg = dict(o=F["o"], d=F["d"], n=F["n"], zone=zone, ebene=e["id"], sweep_punkte=int(len(P)), einzelfotos=len(fotos), bauteile=bauteile, balkenkoepfe=koepfe,
               kanten=[ohne(K) for K in roh], unbestimmt=[ohne(K) for K in unbest], ausschluss=[list(r) for r in R], z_grenzen=[zmin, zmax],
               fenster_widerlegt=fenster_widerlegt(koepfe),
               verworfen=verworfen + [dict(typ="balkenkopf", u=round(h["u"], 2), z=round(h["z"], 2), grund=h["verworfen"]) for h in H if h.get("verworfen")])
    return erg, tafel


def fotos_je_kante(K, e, fotos=(), rast=None):
    """06.12.2026 KET105: Fotos je unbestimmter Kante ZAEHLEN, bevor ein Fotoauftrag entsteht (Kurzkette kurz_20261206_171751 f02 Ost z 27,59: Fotoauftrag, obwohl
    76 der 100 Zonenkameras des Sweeps die Kante im Bild haben (Blickhoehe -7..+70 Grad) - nur 8 der 28 Einzelfoto-Orthos decken die Gesimshoehe).
    (a) kameras_im_bild: Kameras der Ebene (<ebene>/kam_zone.json, Lochkamera ohne Verzeichnung, OHNE Verdeckungspruefung), in denen >= 50 %% der Kante liegen;
    spanne_tan = Spanne von tan(Blickhoehe) dieser Kameras (kappa braucht >= K_SPANNE); (b) einzelorthos: Einzelfoto-Orthos, die die Kante zu >= 50 %% decken."""
    out = dict(kameras_zone=0, kameras_im_bild=0, spanne_tan=0.0, einzelorthos=0, einzelorthos_gesamt=len(fotos))
    try:
        KZ = json.load(open(os.path.join(os.path.dirname(e["sweep"]), "kam_zone.json")))
        o, d, n = (np.asarray(e[k], float) for k in ("o", "d", "n")); us = np.linspace(K["u0"], K["u1"], 9)
        wk = ebene_w(e, 0.5 * (K["u0"] + K["u1"]), K["z"]) + float(K.get("w_med") or 0.0)
        X = np.array([[*(o + uu * d + wk * n), K["z"]] for uu in us]); tans = []
        out["kameras_zone"] = len(KZ)
        for c in KZ.values():
            Xc = X @ np.asarray(c["Rn"], float).T + np.asarray(c["tn"], float)
            if (Xc[:, 2] <= 0).any(): continue
            x = c["f"] * Xc[:, 0] / Xc[:, 2] + c["cx"]; y = c["f"] * Xc[:, 1] / Xc[:, 2] + c["cy"]
            if ((x >= 0) & (x < c["W"]) & (y >= 0) & (y < c["H"])).mean() < 0.5: continue
            v = X[len(X) // 2] - np.asarray(c["C"], float); tans.append(v[2] / max(np.hypot(v[0], v[1]), 1e-6))
        out["kameras_im_bild"] = len(tans); out["spanne_tan"] = round(float(np.ptp(tans)), 3) if tans else 0.0
    except Exception as ex: out["kameras_fehler"] = f"{type(ex).__name__}: {str(ex)[:80]}"
    if rast is not None:
        i = int(round((rast[1] - K["z"]) / rast[2])); j0, j1 = int((K["u0"] - rast[0]) / rast[2]), int((K["u1"] - rast[0]) / rast[2])
        tz = []
        for _, G, Cc in fotos:
            if 0 <= i < G.shape[0] and j1 > j0 and (G[max(0, i - 5):i + 6, max(0, j0):j1] > 0).mean() >= 0.5:
                out["einzelorthos"] += 1
                try:                                                     # 06.12.2026 ABW106: Blickspanne der Fotos, die die Kante WIRKLICH zeigen (Ortho = Sichtpruefung gegen Messkoerper + Nachbarn)
                    o, d, n = (np.asarray(e[k], float) for k in ("o", "d", "n")); Xm = np.array([*(o + 0.5 * (K["u0"] + K["u1"]) * d), K["z"]]); v = Xm - np.asarray(Cc, float)
                    tz.append(v[2] / max(np.hypot(v[0], v[1]), 1e-6))
                except Exception: pass
        out["spanne_tan_orthos"] = round(float(np.ptp(tz)), 3) if tz else 0.0
    return out


def unbestimmte_melden(waende, dmin=None):
    """Schritt 4 Ende: unbestimmte, aber belegte Kanten ohne Bauteil -> NICHT gebaut, mit Grund ('nicht_gebaut') und Fotoauftrag.
    06.12.2026 KET104 (Nutzerregel: jede Seite nur aus ihren EIGENEN Fotos; Masse/Profile einer Seite nie auf eine andere, auch nicht als ANNAHME): ersetzt
    ausladung_uebertragen, das die Ausladung einer anderen Wand gleicher Hoehe uebernahm (main1206b: Gesims f03 -> f00 z 27,40 und f02 z 27,49, f01 -> f03 z 26,23).
    Keine Wand liest hier Bauteile einer anderen. dmin bleibt nur fuer die alte Aufrufform."""
    for fid, W in waende.items():
        W["foto_auftrag"] = []; W["nicht_gebaut"] = []; W["messluecke"] = []
        for K in W["unbestimmt"]:
            if any(B["z0"] - 0.1 <= K["z"] <= B["z1"] + 0.1 and B["u0"] < K["u1"] and K["u0"] < B["u1"] for B in W["bauteile"]): continue
            g = (f"Kante z {K['z']:.2f} u {K['u0']:.2f}..{K['u1']:.2f}: Form belegt ({K['fotos']} Fotos), Ausladung an DIESER Wand nicht gemessen "
                 f"({K.get('ausladung_aus') or 'weder Sweep noch kappa eindeutig'}) - nicht gebaut; Profil anderer Seiten wird nicht uebertragen (Nutzerregel 06.12.2026)")
            fz = K.get("foto_zaehlung") or {}
            W["nicht_gebaut"].append(dict(z=K["z"], u0=K["u0"], u1=K["u1"], fotos=K["fotos"], grund=g, foto_zaehlung=fz or None))
            if int(fz.get("kameras_im_bild") or 0) >= MIN_FOTOS and float(fz.get("spanne_tan") or 0.0) >= K_SPANNE:
                # 06.12.2026 KET105: genug Kameras mit Blickspanne sehen die Kante -> MESSLUECKE der Kette (Sweep/Einzelorthos), kein Fotoauftrag
                W["messluecke"].append(g + f" - MESSLUECKE, kein Fotomangel: {fz['kameras_im_bild']} von {fz['kameras_zone']} Zonenkameras haben die Kante im Bild "
                                       f"(tan-Blickspanne {fz['spanne_tan']:.2f}, ohne Verdeckungspruefung), aber nur {fz.get('einzelorthos', 0)} von "
                                       f"{fz.get('einzelorthos_gesamt', 0)} Einzelfoto-Orthos decken sie und der Sweep hat {K['fotos']} Fotos -> "
                                       + ("Einzelortho-/Sweep-Kamerawahl pruefen" if int(fz.get("einzelorthos") or 0) < MIN_FOTOS and K["fotos"] < int(fz["kameras_im_bild"]) // 2
                                          else "Messverfahren pruefen (genug Fotos, kappa/Sweep uneinig)" if float(fz.get("spanne_tan_orthos", K_SPANNE)) >= K_SPANNE
                                          else "nur Fotos aehnlicher Blickhoehe zeigen die Kante (uebrige verdeckt/zu grob)")
                                       + (f"; sichtbar in {fz.get('einzelorthos', 0)} Einzelorthos, deren tan-Blickspanne {fz.get('spanne_tan_orthos')}; "
                                          f"{int(fz['kameras_im_bild']) - int(fz.get('einzelorthos') or 0)} Kameras im Bild ohne Ortho (Verdecker wie Nachbardach/Kamine oder Aufloesung > Grenze - "
                                          "die Kamerawahl je Hoehenband nimmt alle scharfen Kandidaten, ABW106)" if "spanne_tan_orthos" in fz else ""))
            else:
                W["foto_auftrag"].append(g + " - Fotos dieser Seite von schraeg unten/oben noetig"
                                         + (f" (gezaehlt: {fz.get('kameras_im_bild')} Kameras im Bild, tan-Blickspanne {fz.get('spanne_tan')})" if fz else ""))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("ebenen"); ap.add_argument("fassade")
    ap.add_argument("--fein", default=""); ap.add_argument("--kanten", default=""); ap.add_argument("--aus", default=""); ap.add_argument("--bild", default="")
    ap.add_argument("--fotos", default=None, help="Ordner der Originalfotos (Aufnahmezeit aus EXIF); Standard objekt.json fotos_dir"); ap.add_argument("--nur", nargs="*"); ap.add_argument("--ohne_kappa", action="store_true", help="nur Sweep-Ausladung (Test)")
    ap.add_argument("--bestand", default=None, help="Bestandsbauteile (bauteile.json) fuer den Bestandsschutz; Standard <objekt>/bestand/bauteile.json; '' = aus")
    ap.add_argument("--rueckprojektion", default=None, help="Rueckprojektion AM BESTANDSMODELL (endmodell_tor.json-Form); Standard endmodell_tor.json im Bestands-Audit")
    a = ap.parse_args(argv)
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); au = os.path.join(od, "audit")
    import bestandsschutz as BS
    bp = os.path.join(od, "bestand", "bauteile.json") if a.bestand is None else a.bestand
    bestand, b_audit = BS.bestand_laden(bp, "linie_*")
    rpp = a.rueckprojektion if a.rueckprojektion is not None else (os.path.join(b_audit, "endmodell_tor.json") if b_audit else "")
    rp = BS.rueckprojektion_laden(rpp)
    print(f"BESTANDSSCHUTZ: {len(bestand)} Bestands-Linienbauteile aus {bp or '-'}; Rueckprojektion am Bestand: {len(rp)} Zonen aus {rpp or '-'}", flush=True)
    EJ = lade(os.path.join(a.ebenen, "ebenen.json")); FJ = lade(os.path.join(a.fassade, "fassaden.json"))
    if not EJ or not FJ: print("ebenen.json oder fassaden.json fehlt"); return 1
    FF = {x["id"]: x for x in FJ["fassaden"]}
    F_aud = {k: lade(os.path.join(au, f)) for k, f in (("uhren", "uhren_auto.json"), ("vorbauten", "vorbauten_auto.json"), ("fenster", "fenster_auto.json"),
                                                        ("oeffnungen", "oeffnungen_auto.json"), ("umgang", "umgang_auto.json"), ("ortsteine", "ortsteine_auto.json"))}
    KB = lade(a.kanten) or {}; haufen = KB.get("fehlende_kanten_haufen") or []
    EL = (lade(os.path.join(a.fassade, "elemente.json")) or {}).get("fassaden", {})
    dmin = druck_min(); waende = {}; tafeln = []
    for e in EJ.get("ebenen", []):
        fid = e.get("fassade")
        if e.get("art") != "wand" or fid not in FF or (a.nur and fid not in a.nur) or not os.path.exists(e.get("sweep", "")): continue
        elem = list((EL.get(fid) or {}).get("elemente", [])) + list(((F_aud.get("fenster") or {}).get(fid) or {}).get("fenster", []))
        erg, taf = wand_messen(e, FF[fid], fid, F_aud, a.fein, objp, haufen, elem, dmin, a.ohne_kappa, bestand, rp, fotos_dir=a.fotos)
        waende[fid] = erg; tafeln.append(taf)
        print(f"{fid}: {len(erg['kanten'])} Kanten, {sum(1 for k in erg['kanten'] if k.get('zustand') == 'vor')} vorstehend, "
              f"{sum(1 for k in erg['kanten'] if k.get('zustand') == 'flach')} flach, {len(erg['unbestimmt'])} unbestimmt; Bauteile "
              + ", ".join(f"{B['typ']} z {B['z0']:.2f}-{B['z1']:.2f} u {B['u0']:.1f}..{B['u1']:.1f} a {B['ausladung']:.2f}" for B in erg["bauteile"])
              + "; Balkenkoepfe " + ", ".join(f"{r['n']} x b {r['b']:.2f} z {r['z0']:.2f}-{r['z1']:.2f}" for r in erg["balkenkoepfe"]), flush=True)
    unbestimmte_melden(waende, dmin)
    for fid, W in waende.items():
        for t in W.get("messluecke", []): print(f"{fid}: {t}", flush=True)
    n_max = max([W["sweep_punkte"] for W in waende.values()] or [0])
    for fid, W in waende.items():                                        # 25.11.2026 (1122zd Ost f02: 1707 Kantenpunkte, 0 Kanten - Wand still ohne Ergebnis): duenne Wand MELDEN
        if W["sweep_punkte"] < SWEEP_ANTEIL * n_max:
            ed = os.path.join(a.fein, f"ortho_{fid}_einzeln") if a.fein else ""; ne = len(glob.glob(os.path.join(ed, "*.png"))) if ed and os.path.isdir(ed) else 0
            t = (f"Wand {fid}: Sweep nur {W['sweep_punkte']} Kantenpunkte ({W['sweep_punkte'] / max(n_max, 1):.0%} der bestbelegten Wand), {len(W['kanten'])} waagerechte Kanten - "
                 f"Linien-Bauteile (Gesims/Band/Balkenkoepfe) hier NICHT messbar; {ne} Einzelfoto-Orthos -> Fotos dieser Wand mit Ueberlappung (Fotoauftrag audit/foto_auftrag.md) bzw. Ebenen-Sweep pruefen")
            W["foto_auftrag"].append(t); W["nicht_messbar"] = t; print("WARNUNG " + t, flush=True)
    n_b = sum(len(W["bauteile"]) + len(W["balkenkoepfe"]) for W in waende.values())
    J = dict(quelle="tools/linien_bauteile.py: waagerechte Fotokanten der Wandebenen (ebenen_bauplan sweep.npz) + Ausladung gegen die Blickschraege (Einzelfoto-Orthos) bzw. Sweep-Tiefe",
             zeit=time.strftime("%Y-%m-%d %H:%M"), druck_min_m=round(dmin, 4), kanten_bericht=a.kanten or None, fehlende_kanten_haufen=len(haufen),
             schwellen=dict(Z_BIN=Z_BIN, U_ZELLE=U_ZELLE, RUN_MIN_M=RUN_MIN_M, MIN_FOTOS=MIN_FOTOS, K_SPANNE=K_SPANNE, PAAR_MAX_M=PAAR_MAX_M, GESIMS_ANTEIL=GESIMS_ANTEIL),
             fassaden=waende, n_bauteile=n_b, bestand=dict(datei=bp or None, bauteile=len(bestand), rueckprojektion=rpp or None, zonen=len(rp),
                                                       geschuetzt=sum(1 for W in waende.values() for K in W["kanten"] if (K.get("bestand_schutz") or {}).get("verloren_ohne"))))
    if NCC_LOG:                                                          # 25.11.2026 Schwellen-Beleg: Normkorrelation je Kopf aus der Nullkontrolle (ncc_nullschwelle)
        import schwellen_beleg as SB
        hv = [t for t, an in NCC_LOG if not an]; fb = [an for t, an in NCC_LOG if an]
        J["schwellen_herleitung"] = [SB.herleitung_eintrag("MIN_NCC", float(np.median(hv)) if hv else MIN_NCC,
                                                           f"Nullkontrolle je Kopf ({len(hv)} Koepfe, Schwelle {min(hv):.2f}..{max(hv):.2f})" if hv else "", MIN_NCC,
                                                           (fb[0] if fb else None) if not hv else None, koepfe_fallback=len(fb))]
    aus = a.aus or os.path.join(au, "linien_auto.json"); os.makedirs(os.path.dirname(os.path.abspath(aus)), exist_ok=True)
    json.dump(J, open(aus, "w"), indent=1, ensure_ascii=False, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))
    if a.bild: bild(a.bild, tafeln)
    print(f"-> {aus}: {n_b} Linien-Bauteile" + (f"; Bild {a.bild}" if a.bild else ""))
    return 0 if n_b else 3


if __name__ == "__main__":
    sys.exit(main())
