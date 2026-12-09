#!/usr/bin/env python3
"""wandlage_fotokanten.py - KOERPERWAND AUF DIE FOTOKANTEN-EBENE (24.11.2026, Kettenstufe 'bauplan', nach bauplan_ebenen, vor bauen_mit_bauplan).

Befund 1122x (audit/ebenen_abweichung.json, Fassade f00 'erfunden 0,98 / Form fehlt 0,73'): die Koerperwand lag auf der LoD2-Fassadenebene (w = 0), die triangulierten
Fotokanten 0,32-0,38 m DAHINTER, die dichte Wolke ebenfalls (-0,40). Gemessen an allen Fassaden des Schwabentors: f00 -0,32 / f01 -0,27 (beide Wolke bestaetigt),
f02 nicht belastbar (Wolke -0,36), f03 +0,10 (Wolke 0,00, Fotokanten-Median -0,05: widerspruechlich). KERNMETHODE: Form = Fotokanten, LoD2/Wolke nur Lage-Veto.
Je Wand-Ebene aus <ebenen>/ebenen.json (tools/ebenen_bauplan.py: w = RANSAC-Wandebene der Fotokanten-Sweepzellen, fassade_tiefe 'wand_ebene'):
  Wandlage w = LOTRECHTER Kanten-Median (Median w der Sweep-Punkte auf der ggf. geneigten RANSAC-Ebene +-tol; kanten_beleg), nicht der Ebenenwert am Bezugspunkt
  (28.11.2026: f03 Ebene +0,094 am Boden, 1,5 Grad geneigt, Kanten-Median -0,048 - eine lotrechte Scheibe gehoert auf den Median).
  UEBERNOMMEN nur, wenn
    (a) Fotokanten-Ebene belastbar: Wandebene vorhanden ('neigung' = RANSAC-Ebene, sonst w = 0 Ersatz), Sweep-Punkte >= --min_punkte, Anteil auf der Ebene (+-tol) >= --min_anteil,
        Streuung (Median |w - w_ebene| der Punkte) <= tol (Fototoleranz);
    (b) |w| >= --min_versatz (sonst liegt die Wand schon auf der Ebene - nichts zu tun);
    (c) KEIN Widerspruch der dichten Wolke (nur Lage-Veto): Veto nur, wenn der Modus der Wolken-Tiefe im Wandfeld WEITER als tol von w liegt. Keine/zu wenig Wolke =
        keine Aussage, kein Veto (bis 28.11.: Ablehnung, und Vorzeichenregel 'gleiche Seite' - Wolke wirkte formgebend, Audit 28.11. f03).
  Sonst bleibt die alte Ebene (LoD2) und die Zeile nennt den Grund.
  26.11.2026 (Schwabentor-1122 f02, Freiraum-Tor: Flanke 0,36 m zu weit aussen; fassade_tiefe -0,40 aber 'nicht belastbar' -> keine 'neigung' -> bisher immer 'nein'):
    ohne 'neigung' schaetzt ebene_aus_sweep die (ungeneigte) Ebene aus den Sweep-Punkten selbst - Modus je Hoehenband, nur signifikante Modi nicht am Bandrand, Wert in
    mehreren Baendern einig; (a) gilt dann fuer diesen Beleg, (b)/(c) unveraendert (Wolke nur Lage-Veto bei Widerspruch > tol). Das Suchband zentriert tools/ebenen_bauplan.py
    (wand_mitte, 'w_such' = schwacher fassade_tiefe-Wert). Mit 'neigung' (f00/f01) bitgleich. Test: tools/test_wandlage_sweep_ebene.py.
Verwandt: tools/ebenen_bauplan.py (liefert ebenen.json/Sweep), tools/ebenen_schleife.py (gleiche Korrekturdatei), bauteile.korrekturen_aus_json (Verbraucher). Vorlaeufer: keiner.
Uebernommene Waende werden als Korrektur art 'wandversatz' (id 'wl_<fassade>', quelle dieses Werkzeug) in audit/schleife_korrekturen.json geschrieben; eigene Eintraege
eines frueheren Laufs werden ersetzt, fremde (tools/ebenen_schleife.py) bleiben. Dort liest sie schon jeder Verbraucher:
  bauteile.korrekturen_aus_json(art='wandversatz') setzt die Wand am GRUNDKOERPER (vor Relief/Fenster/Vorbau) als durchgehende Scheibe ueber die ganze Wandbreite zurueck ->
  die Nachbarwaende enden an der neuen Flucht (Ecke ohne Spalt/Ueberlappung); Reliefs/Fotosteine/Ortsteine sitzen per Stab-Sonde auf der gebauten Koerperflaeche
  (fassaden_kette.koerper_flaeche), Uhr (uhren_aus_json) und Zusatzkaesten reichen bis hinter die neue Wand, fenster_aus_json schneidet ab der neuen Wand
  (bauteile.wandversatz_fassade), der Messkoerper (fassade_ortho --messflaeche eben) liegt im naechsten Lauf auf der neuen Wand.
  ANNAHME: das Dach bleibt auf dem LoD2-Grundriss (Traufe steht dann |w| ueber - Dachueberstand); die Scheibe endet an der Fassaden-Oberkante.
06.12.2026 ABW106 ANZUG: zusaetzlich je Wand eine Gerade w(z) durch die Hoehenband-Modi der eigenen Sweep-Kanten (anzug_aus_sweep, Theil-Sen) -> Korrektur
  art 'messflaeche_anzug' (id 'ma_<fassade>'). Nur die Messflaeche der Wandbilder (fassade_ortho --messflaeche eben) liest sie; die Koerperwand bleibt lotrecht.
Ausgabe: je Fassade EINE Zeile 'WANDLAGE fNN: alt w ..., neu w ..., Beleg ..., uebernommen ja/nein (Grund)' + Zeile 'ANZUG fNN: ...' (Kettenlog) + audit/wandlage_fotokanten.json.
Aufruf: wandlage_fotokanten.py <objekt.json> <ebenen-ordner> [--wolke npy] [--fassade <fassade-ordner>] [--tol 0.15] [--trocken]     rc 0 (Bericht; auch wenn nichts uebernommen), rc 3 = keine ebenen.json.
"""
import sys, os, json, argparse, time, numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
QUELLE = "tools/wandlage_fotokanten.py"


def wolke_modus(WO, e, schritt=0.04, reich=2.5, rand=0.5):
    """Modus der Wolken-Tiefe w (gegen die Fassadenebene o/n, + = aussen) im Wandfeld (Zone um 'rand' eingerueckt, |w| < reich). None, wenn < 100 Punkte."""
    if WO is None: return None, 0
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]
    u = (WO[:, :2] - o) @ d; w = (WO[:, :2] - o) @ n; z = WO[:, 2]
    m = (u > u0 + rand) & (u < u1 - rand) & (z > max(z0, 0.0) + rand) & (z < z1 - rand) & (np.abs(w) < reich)
    if m.sum() < 100: return None, int(m.sum())
    h, b = np.histogram(w[m], bins=np.arange(-reich, reich + schritt, schritt)); k = int(np.argmax(h))
    return round(float(b[k] + schritt / 2), 3), int(m.sum())


def kanten_beleg(e, tol=0.15):
    """Fotokanten-Beleg der Wandebene: (punkte, anteil auf der Ebene, Streuung = Median |w - w_ebene|, w_lot). Punkte aus e['sweep'] (falls lesbar), sonst aus ebenen.json.
    w_lot = LOTRECHTE Wandlage der Fotokanten = Median w der Punkte auf der (ggf. geneigten) RANSAC-Ebene (+-tol). 28.11.2026: e['w'] ist der Ebenenwert am Bezugspunkt
    (u_ref, z_ref ~ Boden); bei Neigung (Schwabentor f03: c_z -0,0079/m, 1,5 Grad) liegt er weit neben den Kanten (f03 +0,094 am Boden, Kanten-Median -0,048) - die
    Korrektur setzt aber eine LOTRECHTE Scheibe, deren beste Lage der Median der Kantenpunkte ist. Ohne lesbaren Sweep: w_lot = e['w']."""
    n_ = int(e.get("punkte") or 0); anteil = e.get("auf_ebene_anteil"); streu = None; w_lot = float(e["w"])
    if e.get("sweep") and os.path.exists(e["sweep"]):
        try:
            P = np.load(e["sweep"])["P"].astype(float); o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]
            u = (P[:, :2] - o) @ d; z = P[:, 2]; w_roh = (P[:, :2] - o) @ n; w = w_roh - float(e["w"])
            ne = e.get("neigung")
            if ne: w = w - (ne["b_u"] * (u - ne["u_ref"]) + ne["c_z"] * (z - ne["z_ref"]))
            m = (u >= u0) & (u <= u1) & (z >= max(z0, 0.0)) & (z <= z1); n_ = int(m.sum())
            if n_:
                streu = round(float(np.median(np.abs(w[m]))), 3); auf = m & (np.abs(w) <= tol)
                if auf.sum(): w_lot = float(np.median(w_roh[auf]))
        except Exception: pass
    return n_, anteil, streu, round(w_lot, 3)


def ebene_aus_sweep(e, tol=0.15, min_punkte=300, schritt=0.04):
    """26.11.2026 (Schwabentor-1122 f02: fassade_tiefe nicht belastbar -> keine 'neigung' -> bisher nie verschoben, obwohl Wolke -0,36 und Freiraum-Tor 9 Meldungen):
    ungeneigte Wandebene AUS DEN SWEEP-PUNKTEN SELBST, in Hoehenbaendern (ein Sockel/Anbau unten zaehlt dann nur so viel wie seine Hoehe, nicht wie seine Punktzahl).
      Suchbereich w_such +- band (tools/ebenen_bauplan.py wand_mitte), Histogramm-Schritt 'schritt' (wie wolke_modus); Baender gleicher Hoehe, Anzahl K = sqrt(N / Bins)
      (Wurzelregel: je Band im Mittel sqrt(N * Bins) Punkte); je Band der Modus, gueltig nur wenn
        - signifikant: Gipfel > Mittel + 3 sqrt(Mittel) (Gleichverteilung ueber die Bins = kein Gipfel),
        - NICHT am Rand: nicht im ersten/letzten belegten Bin des Bandes oder daneben (das Suchband ist ENTLANG DES STRAHLS +-band, senkrecht nur +-band*|cos| - liegt die Wand
          ausserhalb, haeufen sich die Treffer am erreichbaren Rand: f02 z 0-6 -0,42..-0,46 bei Band +-0,5 um 0).
      Wand = Wert, auf den die meisten gueltigen Baender (+- tol) zeigen; w = Median dieser Bandmodi. -> dict(w, baender, baender_einig, baender_anteil, punkte (in den einigen
      Baendern), streuung (Median |w - w_wand| dort), auf_ebene_anteil (alle Punkte +- tol), modi) oder (None, Grund)."""
    if not (e.get("sweep") and os.path.exists(e["sweep"])): return None, "kein Sweep"
    try: P = np.load(e["sweep"])["P"].astype(float)
    except Exception as x: return None, f"Sweep nicht lesbar ({str(x)[:60]})"
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    u = (P[:, :2] - o) @ d; z = P[:, 2]; w = (P[:, :2] - o) @ n
    m = (u >= u0) & (u <= u1) & (z >= z0) & (z <= z1); w, z = w[m], z[m]; N = int(m.sum())
    if N < min_punkte: return None, f"nur {N} Sweep-Punkte (< {min_punkte})"
    mitte = float(e.get("w_such", e.get("w", 0.0))); band = float(e.get("band", 0.5))
    bins = np.arange(mitte - band - schritt, mitte + band + 2 * schritt, schritt); nb = len(bins) - 1
    K = max(1, int(round(np.sqrt(N / nb)))); kz = np.linspace(z0, z1, K + 1); modi = []
    for j in range(K):
        mj = (z >= kz[j]) & (z < kz[j + 1]) if j < K - 1 else (z >= kz[j]) & (z <= kz[j + 1])
        if mj.sum() == 0: continue
        h, _ = np.histogram(w[mj], bins=bins); k = int(np.argmax(h)); bel = np.flatnonzero(h); mittel = mj.sum() / nb
        sig = h[k] > mittel + 3 * np.sqrt(mittel); rand = k <= bel[0] + 1 or k >= bel[-1] - 1
        modi.append(dict(z0=round(float(kz[j]), 2), z1=round(float(kz[j + 1]), 2), n=int(mj.sum()), modus=round(float(bins[k] + schritt / 2), 3), gueltig=bool(sig and not rand),
                         grund=("am Rand" if rand else "") + ("" if sig else (" + " if rand else "") + "kein Gipfel")))
    G = [x for x in modi if x["gueltig"]]
    if len(G) < 2: return None, f"nur {len(G)} von {len(modi)} Hoehenbaendern mit gueltigem Modus"
    mv = np.array([x["modus"] for x in G]); cnt = np.array([(np.abs(mv - c) <= tol).sum() for c in mv]); c = mv[int(np.argmax(cnt))]
    ein = np.abs(mv - c) <= tol; w_w = float(np.median(mv[ein]))
    if ein.sum() < 2: return None, "kein Wert in mehreren Hoehenbaendern"
    me = np.zeros(N, bool)
    for x, ok in zip(G, ein):
        if ok: me |= (z >= x["z0"]) & (z <= x["z1"])
    fein = me & (np.abs(w - w_w) <= schritt)                                      # feiner als das Bin-Raster: Median der Punkte im Gipfel-Bin +- 1 Bin der einigen Baender
    if fein.any(): w_w = float(np.median(w[fein]))
    return dict(w=round(w_w, 3), baender=len(modi), baender_gueltig=len(G), baender_einig=int(ein.sum()), baender_anteil=round(float(ein.sum() / len(G)), 3), punkte=int(me.sum()),
                streuung=round(float(np.median(np.abs(w[me] - w_w))), 3), auf_ebene_anteil=round(float((np.abs(w - w_w) <= tol).mean()), 3), suchmitte=round(mitte, 3),
                modi=modi), ""


ANZUG_MAX = 0.035          # |dw/dz| hoechstens tan(2 Grad): Mauer-Anzug alter Tuerme ~0,3-1,5 Grad (RANSAC fassade_tiefe 1122: f00 0,52, f03 1,52 Grad); steiler = Fehlmessung
ANZUG_MIN_SPANNE = 12.0    # m Hoehenspanne der gueltigen Bandmodi (ein Drittel eines 37-m-Turms; ueber kurze Spannen bestimmt Rauschen 0,04 m die Steigung nicht)
ANZUG_MIN_BAENDER = 6      # gueltige Hoehenbaender (Theil-Sen bricht erst bei ~29 % Ausreissern - 6 Baender vertragen 1)


def anzug_aus_sweep(e, tol=0.15, min_punkte=300):
    """06.12.2026 ABW106 MESSFLAECHE MIT ANZUG (Schwabentor-1122: Wandbaender je Hoehe aus den eigenen Sweep-Kanten - f00 -0,39 unten / -0,59 bei z 27, f03 +0,01 /
    -0,19 bei z 31, f02 -0,44 / -0,76 bei z 33): die Messflaeche der Wandbilder (fassade_ortho --messflaeche eben) war eine LOTRECHTE Scheibe auf dem Kanten-Median
    (unten dicht belegt) -> oben lag sie 0,15-0,3 m vor der Wand; jedes Einzelfoto bildet eine Kante dann um dw * tan(Blickhoehe) versetzt ab (f02 Gesims z 27,0-27,6
    je Foto). Hier: Gerade w(z) = a + c_z (z - z_ref) durch die gueltigen Hoehenband-Modi von ebene_aus_sweep (eigene triangulierte Fotokanten, keine Wolke),
    Theil-Sen (Median der paarweisen Steigungen, robust gegen Gesims/Erker-Baender), a = Median der Modi minus Steigung. Gueltig nur mit >= ANZUG_MIN_BAENDER Baendern
    ueber >= ANZUG_MIN_SPANNE m, |c_z| <= ANZUG_MAX, Restfehler (Median |Modus - Gerade|) <= tol. -> (dict(a, c_z, z_ref, baender, spanne, resid, hub_m, modi), '') oder (None, Grund)."""
    es, warum = ebene_aus_sweep(e, tol, min_punkte)
    if es is None: return None, warum
    G = [x for x in es["modi"] if x["gueltig"]]
    if len(G) < ANZUG_MIN_BAENDER: return None, f"nur {len(G)} gueltige Hoehenbaender (< {ANZUG_MIN_BAENDER})"
    z = np.array([0.5 * (x["z0"] + x["z1"]) for x in G]); w = np.array([x["modus"] for x in G]); sp = float(np.ptp(z))
    if sp < ANZUG_MIN_SPANNE: return None, f"Hoehenspanne {sp:.1f} m < {ANZUG_MIN_SPANNE}"
    i, j = np.triu_indices(len(z), 1); dz = z[j] - z[i]; ok = np.abs(dz) >= 1.0
    if ok.sum() < 3: return None, "zu wenige Bandpaare"
    c = float(np.median((w[j] - w[i])[ok] / dz[ok])); z_ref = float(np.median(z)); a = float(np.median(w - c * (z - z_ref)))
    res = float(np.median(np.abs(w - (a + c * (z - z_ref)))))
    E = dict(a=round(a, 3), c_z=round(c, 5), z_ref=round(z_ref, 2), baender=len(G), spanne=round(sp, 1), resid=round(res, 3), hub_m=round(c * sp, 3),
             modi=[[round(float(zz), 2), round(float(ww), 3)] for zz, ww in zip(z, w)])
    if abs(c) > ANZUG_MAX: return None, f"Steigung {c:+.4f} > {ANZUG_MAX} (Fehlmessung)"
    if res > tol: return None, f"Restfehler {res:.3f} > {tol} (Baender uneinig)"
    return E, ""


def anzug_korrektur(e, A):
    """Korrektureintrag art 'messflaeche_anzug' (nur fassade_ortho --messflaeche eben liest ihn; der Generator setzt die Koerperwand weiter lotrecht per 'wandversatz')."""
    return dict(id=f"ma_{e['fassade']}", ebene=e["id"], art="messflaeche_anzug", schluessel=None, fassade=e["fassade"], o=e["o"], d=e["d"], n=e["n"],
                w_a=A["a"], c_z=A["c_z"], z_ref=A["z_ref"], angenommen=True, quelle=QUELLE, zeit=time.strftime("%Y-%m-%d %H:%M"),
                grund=f"Messflaeche {e['id']}: w(z) = {A['a']:+.3f} {A['c_z']:+.5f} (z - {A['z_ref']:.1f}) aus {A['baender']} Hoehenband-Modi der eigenen Fotokanten "
                      f"(Spanne {A['spanne']} m, Hub {A['hub_m']:+.2f} m, Restfehler {A['resid']} m)", beleg=A)


def entscheiden(e, w_wolke, tol=0.15, min_punkte=300, min_anteil=0.5, min_versatz=0.08, w_alt=0.0):
    """Eine Wand: -> dict(alt_w, neu_w, uebernommen, grund, beleg). alt_w = Koerperwand (LoD2-Fassadenebene, w 0). KERNMETHODE: die LAGE kommt aus den Fotokanten,
    die Wolke ist nur Lage-VETO. Uebernommen, wenn
      (a) Fotokanten belastbar: RANSAC-Wandebene, Punkte >= min_punkte, Anteil auf der Ebene >= min_anteil, Streuung <= tol (Fototoleranz);
      (b) |w_lot - alt| >= min_versatz (sonst liegt die Wand schon auf den Kanten);
      (c) KEIN WIDERSPRUCH der Wolke: Veto nur, wenn die Wolke eine eigene Flaeche (Modus, >= 100 Punkte) WEITER als tol von w_lot zeigt.
          Keine Wolke / zu wenig Punkte = keine Aussage (frueher Ablehnung). Wolke innerhalb tol = vereinbar, auch mit anderem Vorzeichen gegen alt_w
          (28.11.2026: f03 Wolke +0,000 lag 0,094 neben den Kanten - unter der Toleranz, trotzdem 'bestaetigt nicht' = Wolke wirkte formgebend).
    26.11.2026: ohne 'neigung' (fassade_tiefe nicht belastbar) wird die Ebene aus den Sweep-Punkten selbst geschaetzt (ebene_aus_sweep); Guard (a) gilt dann fuer den
    Hoehenband-Beleg (Anteil = Anteil der gueltigen Hoehenbaender, die auf die Wand zeigen; Punkte/Streuung in diesen Baendern), (b) und (c) unveraendert."""
    if not e.get("neigung"):
        es, warum = ebene_aus_sweep(e, tol, min_punkte)
        if es is None:
            n_, anteil, streu, _ = kanten_beleg(e, tol)
            beleg = dict(w_fotokanten=round(float(e["w"]), 3), w_ebene_bezug=round(float(e["w"]), 3), punkte=n_, auf_ebene_anteil=anteil, streuung=streu, ransac=False, w_wolke=w_wolke, w_quelle=e.get("w_quelle"))
            return dict(id=e["id"], fassade=e["fassade"], alt_w=round(w_alt, 3), neu_w=round(w_alt, 3), uebernommen=False,
                        grund=f"keine RANSAC-Wandebene der Fotokanten (fassade_tiefe nicht belastbar) und keine Ebene aus den Sweep-Punkten ({warum})", beleg=beleg)
        w = es["w"]; n_, anteil, streu = es["punkte"], es["baender_anteil"], es["streuung"]
        beleg = dict(w_fotokanten=round(w, 3), w_ebene_bezug=round(float(e["w"]), 3), punkte=n_, auf_ebene_anteil=anteil, streuung=streu, ransac=False, w_wolke=w_wolke, w_quelle="sweep_hoehenbaender",
                     suchmitte=es["suchmitte"], suchmitte_quelle=e.get("w_quelle"), baender=dict((k, es[k]) for k in ("baender", "baender_gueltig", "baender_einig")),
                     punkte_auf_ebene_alle=es["auf_ebene_anteil"], modi=es["modi"])
        return _guards(e, w, n_, anteil, streu, beleg, w_wolke, tol, min_punkte, min_anteil, min_versatz, w_alt, [])
    n_, anteil, streu, w = kanten_beleg(e, tol)
    beleg = dict(w_fotokanten=w, w_ebene_bezug=round(float(e["w"]), 3), punkte=n_, auf_ebene_anteil=anteil, streuung=streu, ransac=bool(e.get("neigung")), w_wolke=w_wolke)
    return _guards(e, w, n_, anteil, streu, beleg, w_wolke, tol, min_punkte, min_anteil, min_versatz, w_alt, [])


def _guards(e, w, n_, anteil, streu, beleg, w_wolke, tol, min_punkte, min_anteil, min_versatz, w_alt, gr):
    """Guards (a)-(c) des Kopfs auf einen Fotokanten-Beleg (RANSAC-Weg oder ebene_aus_sweep) -> Entscheidungs-dict."""
    if n_ < min_punkte: gr.append(f"nur {n_} Fotokantenpunkte (< {min_punkte})")
    if anteil is None or anteil < min_anteil: gr.append(f"Anteil auf der Ebene {anteil} (< {min_anteil})")
    if streu is None or streu > tol: gr.append(f"Streuung {streu} m (> {tol})")
    if abs(w - w_alt) < min_versatz: gr.append(f"Versatz {w - w_alt:+.3f} m unter {min_versatz} m - Wand liegt schon auf der Ebene")
    if w_wolke is not None and abs(w_wolke - w) > tol: gr.append(f"Wolke widerspricht (Wolke {w_wolke:+.3f}, Fotokanten {w:+.3f}, Abstand {abs(w_wolke - w):.3f} > Toleranz {tol}) - Lage-Veto")
    ok = not gr
    gut = "Fotokanten belastbar, " + ("keine Wolken-Gegenprobe (keine Aussage, kein Veto)" if w_wolke is None else f"Wolke vereinbar ({w_wolke:+.3f}, <= {tol} m)")
    return dict(id=e["id"], fassade=e["fassade"], alt_w=round(w_alt, 3), neu_w=round(w if ok else w_alt, 3), uebernommen=ok, grund="; ".join(gr) if gr else gut + (" (Ebene aus Sweep-Hoehenbaendern)" if beleg.get("w_quelle") == "sweep_hoehenbaender" else ""), beleg=beleg)


def ecken_u(e, nachbarn, winkel=5.0, such=1.0, ueber=0.05):
    """Wandenden an den AUSSENECKEN: je Ende die Nachbarfassade (fassaden.json), deren Normale um < winkel Grad in Richtung -d (Ende u0) bzw. +d (Ende u1) zeigt und deren
    Ebene die Wandlinie innerhalb 'such' m vom Zonenende schneidet -> u der Nachbarebene + 'ueber' (Scheibe reicht 5 cm in die Luft ueber die Ecke, kein Restgrat, kein
    koplanarer Schnitt). Die Zone der Fassade endet oft vor/hinter der Ecke (Schwabentor f00: Zone -6,02, Ecke f02 -6,19). Ohne passenden Nachbarn (Innenecke, Freiende):
    Zonenende. -> (u0, u1, belege)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); u0, u1 = float(e["zone"][0]), float(e["zone"][1]); c = np.cos(np.radians(winkel)); bel = {}
    for ende, s_ in (("u0", -1.0), ("u1", 1.0)):
        best = None
        for F in nachbarn:
            nb = np.array(F["n"], float); dn = float(d @ nb)
            if s_ * dn < c: continue
            u_ = float((np.array(F["o"], float) - o) @ nb / dn); ue = u0 if ende == "u0" else u1
            if abs(u_ - ue) <= such and (best is None or abs(u_ - ue) < abs(best[0] - ue)): best = (u_, F.get("id"))
        if best:
            bel[ende] = dict(nachbar=best[1], u_ecke=round(best[0], 3))
            if ende == "u0": u0 = best[0] - ueber
            else: u1 = best[0] + ueber
    return u0, u1, bel


def korrektur(e, E, nachbarn=()):
    """Korrektureintrag art 'wandversatz' (Format wie tools/ebenen_schleife.py) fuer bauteile.korrekturen_aus_json: Scheibe ueber die GANZE Wand bis an die Aussenecken
    (ecken_u), z vom Boden (5 cm darunter, kein Restsplitter an der Grundflaeche) bis zur Fassaden-Oberkante."""
    _, _, z0, z1 = e["zone"]; u0, u1, bel = ecken_u(e, nachbarn); E["beleg"]["ecken"] = bel
    return dict(id=f"wl_{e['fassade']}", ebene=e["id"], art="wandversatz", schluessel=None, fassade=e["fassade"], o=e["o"], d=e["d"], n=e["n"], u0=round(u0, 3), u1=round(u1, 3), z0=min(z0, 0.0) - 0.05, z1=z1,
                w_ist=E["alt_w"], w_soll=E["neu_w"], angenommen=True, quelle=QUELLE, zeit=time.strftime("%Y-%m-%d %H:%M"),
                grund=f"Wandebene {e['id']} aus Fotokanten {E['neu_w']:+.2f} m (lotrechter Kanten-Median) gegen die Koerperwand (Wolke {('%+.2f' % E['beleg']['w_wolke']) if E['beleg']['w_wolke'] is not None else 'keine'}); {E['beleg']['punkte']} Kantenpunkte, Streuung {E['beleg']['streuung']} m")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("ebenen"); ap.add_argument("--wolke"); ap.add_argument("--fassade", help="Fassaden-Ordner (fassaden.json): Nachbarebenen fuer die Wandenden an den Ecken"); ap.add_argument("--tol", type=float, default=0.15)
    ap.add_argument("--min_punkte", type=int, default=300); ap.add_argument("--min_anteil", type=float, default=0.5); ap.add_argument("--min_versatz", type=float, default=0.08)
    ap.add_argument("--trocken", action="store_true", help="nur messen und Zeilen ausgeben, nichts schreiben"); a = ap.parse_args()
    ej = os.path.join(a.ebenen, "ebenen.json"); od = os.path.dirname(os.path.abspath(a.objekt)); A = os.path.join(od, "audit"); kp = os.path.join(A, "schleife_korrekturen.json")
    if not os.path.exists(ej):
        if os.path.exists(kp) and not a.trocken:      # Altstand: eigene Eintraege eines frueheren Laufs entfernen (ohne Beleg dieses Laufs gilt die alte Ebene)
            KO = json.load(open(kp)); KO["korrekturen"] = [k for k in KO.get("korrekturen", []) if k.get("quelle") != QUELLE]; json.dump(KO, open(kp, "w"), indent=1)
        print(f"WANDLAGE: {ej} fehlt - Koerperwaende bleiben auf der LoD2-Ebene"); return 3
    os.makedirs(A, exist_ok=True)
    WO = np.asarray(np.load(a.wolke, mmap_mode="r")[::4, :3], dtype=np.float64) if a.wolke and os.path.exists(a.wolke) else None
    fj = os.path.join(a.fassade, "fassaden.json") if a.fassade else ""; NB = json.load(open(fj))["fassaden"] if fj and os.path.exists(fj) else []
    ER = []; KN = []
    for e in json.load(open(ej))["ebenen"]:
        if e.get("art") != "wand": continue
        ww, nw = wolke_modus(WO, e); E = entscheiden(e, ww, a.tol, a.min_punkte, a.min_anteil, a.min_versatz); E["beleg"]["wolke_punkte"] = nw; ER.append(E)
        if E["uebernommen"]: KN.append(korrektur(e, E, [F for F in NB if F.get("id") != e["fassade"]]))
        AZ, az_g = anzug_aus_sweep(e, a.tol, a.min_punkte); E["anzug"] = AZ or dict(grund=az_g)
        if AZ: KN.append(anzug_korrektur(e, AZ))
        print(f"ANZUG {e['fassade']}: " + (f"w(z) = {AZ['a']:+.3f} {AZ['c_z']:+.5f} (z - {AZ['z_ref']:.1f}), Hub {AZ['hub_m']:+.2f} m ueber {AZ['spanne']} m, {AZ['baender']} Baender, Restfehler {AZ['resid']} -> Messflaeche der Wandbilder"
                                           if AZ else f"keiner ({az_g}) - Messflaeche lotrecht"), flush=True)
        b = E["beleg"]
        print(f"WANDLAGE {E['fassade']}: alt w {E['alt_w']:+.3f} m, neu w {E['neu_w']:+.3f} m, Beleg Fotokanten {b['w_fotokanten']:+.3f} lotrecht (Ebene am Bezugspunkt {b['w_ebene_bezug']:+.3f}, {b['punkte']} Pkt, {b['auf_ebene_anteil']} auf Ebene, "
              f"Streuung {b['streuung']}) Wolke {('%+.3f' % b['w_wolke']) if b['w_wolke'] is not None else '-'} ({nw} Pkt), uebernommen {'ja' if E['uebernommen'] else 'nein'} ({E['grund']})"
              + (f", Ecken {b['ecken']}" if b.get("ecken") else ""), flush=True)
    if a.trocken: print(f"-> TROCKEN: {sum(k['art'] == 'wandversatz' for k in KN)} von {len(ER)} Waenden wuerden auf die Fotokanten-Ebene gesetzt (nichts geschrieben)"); return 0
    KO = json.load(open(kp)) if os.path.exists(kp) else dict(quelle=QUELLE, korrekturen=[])
    # 09.12.2026 KET144: Rahmen-Stempel (schon angewandte Lotkorrektur der Ausrichtung, tools/lot_wandneigung.rahmen_lot) - die naechste Lotkorrektur rechnet
    # die hier gemessene Neigung in den dann gueltigen Rahmen um (keine Pendelei, wenn die Ausrichtung neu und ungedreht entsteht)
    try:
        sys.path.insert(0, HIER); import lot_wandneigung as _LW
        _rl = _LW.rahmen_lot(os.path.join(od, "messprotokoll", f"SFM-AUSRICHTUNG-{os.path.basename(od)}.json"))
        for k in KN:
            if k["art"] == "messflaeche_anzug": k["rahmen_lot_cm_m"] = _rl
    except Exception as e_: print("Rahmen-Stempel Lot nicht gesetzt:", type(e_).__name__, e_, flush=True)
    KO["korrekturen"] = [k for k in KO.get("korrekturen", []) if k.get("quelle") != QUELLE] + KN
    json.dump(KO, open(kp, "w"), indent=1)
    json.dump(dict(quelle=QUELLE, zeit=time.strftime("%Y-%m-%d %H:%M"), tol=a.tol, waende=ER), open(os.path.join(A, "wandlage_fotokanten.json"), "w"), indent=1)
    print(f"-> {sum(k['art'] == 'wandversatz' for k in KN)} von {len(ER)} Waenden auf die Fotokanten-Ebene gesetzt, {sum(k['art'] == 'messflaeche_anzug' for k in KN)} Messflaechen mit Anzug ({kp})"); return 0


if __name__ == "__main__": sys.exit(main())
