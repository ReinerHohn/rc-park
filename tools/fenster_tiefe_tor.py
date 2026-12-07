#!/usr/bin/env python3
"""fenster_tiefe_tor.py - Fensterliste (audit/fenster_auto.json) mit dem Ebenen-Sweep pruefen und ergaenzen (21.11.2026, Kettenstufe 'bauplan').

Anlass (Schwabentor von null, 21.11.): OWLv2 hielt die hellen Felder zwischen den Erker-Konsolen mit 10 von 10 Stimmen fuer Fenster; die zwei echten Rundbogenfenster
fielen an der Stimmenschwelle durch (3 von 7). Die Tiefe trennt beides (gemessen, fassade/tiefe_f00.npz):
  echte Fenster: 51-68 % der sicheren Zellen > 0,1 m HINTER der Wand (Nische/Laibung), <= 24 % davor;
  Konsolenfelder: 0-1 % dahinter, 23-40 % > 0,3 m DAVOR (Streben, Erkerboden).
Regeln (KERNMETHODE: Erkennen = Zone, Entscheidung aus der Triangulation):
  VERWERFEN  ein gelistetes Fenster, wenn >= --min_gut sichere Zellen und hinten < --hinten_min und vorn >= --vorn_max (etwas steht davor, keine Nische).
  ERGAENZEN  ein Erkennerkasten 'fenster' unter der Stimmenschwelle (>= 2 Stimmen), wenn hinten >= --hinten_neu und vorn < --vorn_max und er kein gelistetes Fenster schneidet.
  Ohne Tiefenkarte, zu wenig sichere Zellen im Kasten oder < --ring_min im 0,5-m-Ring: unveraendert (kein Urteil ohne Messung; Schwabentor f03).
  'Keine Nische' (hinten < 5 %) gilt nur, wenn der Sweep das Loch aufloesen kann: liegt im Kasten ein dunkles Loch (feines Wandbild, loch_gewaende.loch_messen) mit
  kleinerer Seite < 2 x Sweep-Mittelungsfenster (tiefe_fNN.npz 'fenster_m', sonst 11 Zellen), bleibt der Kasten (kein Urteil; Schwabentor-1122 Sued 24.11.2026).
  'Etwas steht davor' (vorn >= --vorn_max) und die Vorbau-Regel gelten unveraendert.
Aufruf:  fenster_tiefe_tor.py <fenster_auto.json> <fassade-ordner (elemente.json, tiefe_fNN.npz, vorbauten_fNN.json)>
Schreibt fenster_auto.json neu (Eingang als fenster_auto_roh.json daneben) und fenster_tiefe_tor.json (Begruendung je Kasten). rc 0.
Eingang (07.12.2026 TOR130): ist fenster_auto.json schon die Ausgabe des Bauplan-Fensterblocks (Kette 'ab bauplan'), gilt die Rohliste der Stufe 'fenster'
(fenster_auto_roh.json) - nie die alt gefilterte Endliste. Test tools/test_fenster_tiefe_eingang.py.
"""
import sys, os, json, argparse, shutil, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


HINTEN_M, VORN_M, RING_M, BEZUG_MIN_ZELLEN = 0.1, 0.3, 0.5, 10     # Nische = > 0,1 m hinter der Wand, 'davor' = > 0,3 m vor der Wand, Ring 0,5 m (seit 21.11.2026)


def wand_bezug(w_ring, w_wand, hinten=HINTEN_M, vorn=VORN_M, n_min=BEZUG_MIN_ZELLEN):
    """07.12.2026 (TOR119, Sued f01 main1207b): Bezugsebene einer Kastenmessung = Wand AM ORT, nicht die haeufigste Tiefe der ganzen Fassade (w_wand,
    vorbauten_fNN.json wand_versatz_m). Die Fassade ist nicht eben (Anzug, Versatz je Hoehe): Sued f01 -0,30 gesamt, Ring um das Fenster -0,20 - der Fensterkern
    -0,25..-0,35 lag gegen -0,30 'nicht hinten' (0 %), gegen die Wand am Ort 32 % > 0,1 m dahinter. Bezug = Median der sicheren Ringzellen im Wandband der Fassade
    (w_wand - hinten .. w_wand + vorn: weder Nische noch Vorbau nach derselben Regel); weniger als n_min solche Zellen -> w_wand. -> (bezug, quelle)."""
    w_ring = np.asarray(w_ring, float); band = w_ring[(w_ring >= w_wand - hinten) & (w_ring <= w_wand + vorn)]
    if band.size < n_min: return float(w_wand), "fassade"
    return float(np.median(band)), "ring"


def anteile(npz, w_wand, b, mit_bezug=False):
    w, g, c, u0, z1 = npz["w"], npz["gut"], float(npz["zelle"]), float(npz["u0"]), float(npz["z1"]); H, W = w.shape
    ix = lambda u: int(np.clip((u - u0) / c, 0, W)); iz = lambda z: int(np.clip((z1 - z) / c, 0, H))
    G = g[iz(b[3]):iz(b[2]), ix(b[0]):ix(b[1])]
    if G.size == 0: return (0.0, 0.0, 0.0, 0.0) + ((float(w_wand),) if mit_bezug else ())
    r = RING_M; S_ = (slice(iz(b[3] + r), iz(b[2] - r)), slice(ix(b[0] - r), ix(b[1] + r))); GR = g[S_].copy(); GR[iz(b[3]) - iz(b[3] + r):iz(b[2]) - iz(b[3] + r), ix(b[0]) - ix(b[0] - r):ix(b[1]) - ix(b[0] - r)] = False
    ring = float(GR.sum() / max(1, GR.size - G.size))      # Anteil sicherer Zellen im 0,5-m-Ring: misst der Sweep hier ueberhaupt? (Schwabentor f03: 33-58 % -> kein Urteil)
    bez, _ = wand_bezug(w[S_][GR], w_wand)
    A = w[iz(b[3]):iz(b[2]), ix(b[0]):ix(b[1])] - bez
    erg = (float(G.mean()), float((G & (A < -HINTEN_M)).mean()), float((G & (A > VORN_M)).mean()), ring)
    return erg + ((bez,) if mit_bezug else ())


def sweep_fenster_m(npz):
    """Kosten-Mittelungsfenster des Ebenen-Sweeps (m): fassade_tiefe.py speichert es als 'fenster_m' (seit 24.11.2026), aeltere Karten: Vorgabe 11 Zellen."""
    return float(npz["fenster_m"]) if "fenster_m" in getattr(npz, "files", npz) else 11 * float(npz["zelle"])


class Wandbilder:
    """Feines Wandbild je Fassade (loch_gewaende.wandbild + Raster aus fassaden.json), einmal geladen. None = keins da."""
    def __init__(self, ordner_liste):
        self.ordner = [o for o in ordner_liste if o and os.path.exists(os.path.join(o, "fassaden.json"))]; self.cache = {}
    def __call__(self, fid):
        if fid in self.cache: return self.cache[fid]
        import loch_gewaende as LG
        erg = None
        for o in self.ordner:
            FF = {F["id"]: F for F in json.load(open(os.path.join(o, "fassaden.json")))["fassaden"]}; bgr = LG.wandbild(o, fid)
            if fid in FF and bgr is not None and "raster" in FF[fid]:
                rs = FF[fid]["raster"]; erg = (bgr, LG.Raster(rs["u0"], rs["z1"], rs["zelle"], *bgr.shape[:2])); break
        self.cache[fid] = erg; return erg


def loch_unter_aufloesung(wb, kasten, agg):
    """24.11.2026 (Schwabentor-1122 Sued, Lauf 1122u): das einzige Suedfenster (vergittertes Stichbogenfenster im Sandsteingewaende, 3 Fotos) wurde als 'keine Nische'
    VERWORFEN - der Sweep mittelt seine Kosten ueber agg = 0,44 m, das Loch ist ~0,45 m breit: jede Zelle im Loch sieht ueberwiegend Gewaende/Wand und bekommt die
    Wandtiefe (hinten 0 %, sicher 100 %). 'Keine Nische' ist dort keine Messung. Hier: dunkles Loch im Kasten (loch_gewaende.loch_messen: dunkel gegen Wand UND
    Gewaende, >= 40 % Fuellung, Mitte in der Zone) mit kleinerer Seite < 2 x agg -> der Sweep loest es nicht auf -> (True, Text). Helle Felder (Konsolenfelder) haben
    kein dunkles Loch und bleiben beurteilbar."""
    if wb is None: return False, None
    import loch_gewaende as LG
    bgr, R = wb
    try: erg = LG.loch_messen(bgr, R, kasten)
    except Exception as e: return False, f"Lochmessung Fehler {e}"
    if "loch" not in erg: return False, erg.get("fehler")
    L = erg["loch"]; s = min(L["u1"] - L["u0"], L["z1"] - L["z0"])
    if s < 2 * agg: return True, f"dunkles Loch {L['u1'] - L['u0']:.2f} x {L['z1'] - L['z0']:.2f} m < 2 x Sweep-Mittelung {agg:.2f} m - Sweep loest die Nische nicht auf"
    return False, f"dunkles Loch {L['u1'] - L['u0']:.2f} x {L['z1'] - L['z0']:.2f} m >= 2 x Sweep-Mittelung - Sweep-Urteil gilt"


# 07.12.2026 (TOR130, Sued-Fenster u -0,64..0,34 z 23,1..24,6): der Bauplan-Fensterblock (dieses Tor, nischen_fenster, schlitze_wandbild, loch_gewaende,
# oeffnung_bauart, ...) filtert und ergaenzt fenster_auto.json IN PLACE. Startet eine (Kurz-)Kette 'ab bauplan', liegt dort die ENDLISTE des Vorlaufs - was eine
# fruehere Codefassung verwarf, kaeme nie zurueck (der Vorlauf verwarf das Fenster mit dem alten Bezug, TOR119 haette es behalten). Fester Eingang des Blocks
# = Erkennerliste der Stufe 'fenster' (fenster_auto_roh.json, von diesem Tor beim ersten Durchgang daneben gelegt). Erkennung 'schon verarbeitet':
# Marke MARKE je Fassade (setzt dieses Tor) oder ein Eintrag mit Quelle einer Bauplan-Fensterstufe (Endlisten vor Einfuehrung der Marke).
MARKE = "bauplan_stufe"
BAUPLAN_STUFEN = ("fenster_tiefe_tor", "nischen_fenster", "schlitze_wandbild", "loch_gewaende", "oeffnung_bauart", "laibung", "sohlbank", "gewaende_vorderseite", "portal_profil")


def verarbeitet(J):
    """-> Grund (str), wenn J schon durch den Bauplan-Fensterblock lief, sonst ''."""
    for fid, F in (J.items() if isinstance(J, dict) else ()):
        if not isinstance(F, dict): continue
        if F.get(MARKE): return f"{fid}: Marke {MARKE}={F[MARKE]}"
        for q in F.get("fenster") or []:
            if not isinstance(q, dict): continue
            qs = [q.get("quelle"), q.get("form_quelle"), (q.get("loch") or {}).get("quelle") if isinstance(q.get("loch"), dict) else None,
                  (q.get("gestalt_quelle") or {}).get("werkzeug") if isinstance(q.get("gestalt_quelle"), dict) else None]
            for s in qs:
                if isinstance(s, str) and any(s.startswith(st) for st in BAUPLAN_STUFEN): return f"{fid}: Eintrag u {q.get('u0')} z {q.get('z0')} aus '{s[:40]}'"
    return ""


def eingang(fenster):
    """Fester Eingang des Bauplan-Fensterblocks -> (Liste, Pfad der Rohliste). Unverarbeitete Liste (Stufe 'fenster' lief) = Eingang und neue Rohliste;
    schon verarbeitete Liste -> unverarbeitete Rohliste daneben (nicht ueberschrieben); fehlt sie oder ist selbst verarbeitet -> WARNUNG, Liste wie sie ist."""
    roh = fenster[:-5] + "_roh.json"; J = json.load(open(fenster)); grund = verarbeitet(J)
    if not grund: shutil.copy(fenster, roh); return J, roh
    R = json.load(open(roh)) if os.path.exists(roh) else None
    if R is not None and not verarbeitet(R):
        print(f"EINGANG: {os.path.basename(fenster)} lief schon durch den Bauplan-Fensterblock ({grund}) -> Rohliste {os.path.basename(roh)} der Stufe 'fenster' als Eingang", flush=True)
        return R, roh
    print(f"WARNUNG EINGANG: {os.path.basename(fenster)} lief schon durch den Bauplan-Fensterblock ({grund}), aber keine unverarbeitete Rohliste "
          f"({'fehlt' if R is None else 'selbst verarbeitet'}) - Fenster, die ein frueherer Lauf verwarf, kommen nicht zurueck; Kette ab 'fenster' starten", flush=True)
    if R is None: shutil.copy(fenster, roh)
    return J, roh


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("ordner")
    ap.add_argument("--min_gut", type=float, default=0.3); ap.add_argument("--hinten_min", type=float, default=0.15); ap.add_argument("--vorn_max", type=float, default=0.2)
    ap.add_argument("--hinten_neu", type=float, default=0.4); ap.add_argument("--ring_min", type=float, default=0.7, help="Anteil sicherer Sweep-Zellen im Ring um den Kasten, ab dem geurteilt wird")
    ap.add_argument("--fein", help="feines Wandbild-Ordner (fassade_fein); Vorgabe <ordner>_fein, sonst die Orthos im Fassadenordner"); a = ap.parse_args()
    wbild = Wandbilder([a.fein or a.ordner.rstrip("/") + "_fein", a.ordner])
    J, roh = eingang(a.fenster); E = json.load(open(os.path.join(a.ordner, "elemente.json")))["fassaden"]; bericht = {}
    VB = {}; vj_ = os.path.join(os.path.dirname(os.path.abspath(a.fenster)), "vorbauten_auto.json")      # Vorbauten (Stufe bauplan): Bereich je Gruppe inkl. Streben bis z_fuss
    if os.path.exists(vj_):
        for F_ in json.load(open(vj_)).get("fassaden", []):
            # 22.11.2026 (1122n: 'Fenster' zwischen den Erker-Streben): Vorbau-Raum reicht bis zum tiefsten gemessenen Teil darunter - Strebenfuss/Konsolen aus den Fotokanten
            # (kanten_mass, ebenen_masse) ebenso wie aus der Galerie-Messung; vorher nur galerie.z_fuss (Katalogzweig, im Kantenzweig leer).
            def _unten(g_):
                km_ = g_.get("kanten_mass") or {}
                return min([g_["z0"]] + [x_ for x_ in ((g_.get("galerie") or {}).get("z_fuss"), (km_.get("streben") or {}).get("z_fuss"), (km_.get("konsolen") or {}).get("z_unten")) if x_ is not None])
            VB[F_["id"]] = [dict(u0=g_["u0"], u1=g_["u1"], z0=_unten(g_), z1=g_["z1"]) for g_ in F_["gruppen"]]
    for fid, F in J.items():
        if not isinstance(F, dict) or "fenster" not in F: continue
        nz = os.path.join(a.ordner, f"tiefe_{fid}.npz"); vj = os.path.join(a.ordner, f"vorbauten_{fid}.json")
        if not os.path.exists(nz): bericht[fid] = "keine Tiefenkarte - unveraendert"; continue
        npz = np.load(nz); ww = json.load(open(vj)).get("wand_versatz_m", 0.0) if os.path.exists(vj) else 0.0; neu = []; br = []
        for q in F["fenster"]:
            gu, hi, vo, ri, bez = anteile(npz, ww, (q["u0"], q["u1"], q["z0"], q["z1"]), mit_bezug=True)
            urteilbar = gu >= a.min_gut and ri >= a.ring_min
            davor = urteilbar and hi < a.hinten_min and vo >= a.vorn_max
            keine_nische = urteilbar and hi < 0.05 and not davor      # 21.11.: hi < 5 % = gar keine Nische (Konsolenfeld im Zweitlauf: hinten 0 %, vorn nur 14 %)
            klein = None
            if keine_nische:      # 24.11.: nur wenn der Sweep das Loch ueberhaupt aufloesen kann (kleines dunkles Loch: Wandtiefe ist Mittelung, keine Messung)
                ja_, klein = loch_unter_aufloesung(wbild(fid), (q["u0"], q["u1"], q["z0"], q["z1"]), sweep_fenster_m(npz))
                if ja_: keine_nische = False
                else: klein = None
            weg = davor or keine_nische
            vb_ = [g_ for g_ in VB.get(fid, []) if min(q["u1"], g_["u1"]) > max(q["u0"], g_["u0"]) and min(q["z1"], g_["z1"]) > max(q["z0"], g_["z0"])]
            if vb_ and not weg and hi < a.hinten_neu: weg = True      # Kasten liegt hinter/unter einem gebauten Vorbau (Galerie, Streben) und zeigt keine deutliche Nische
            # 07.12.2026: Grund einzeln (vorher fuer alle drei Wege 'etwas steht davor, keine Nische' - TOR119 'keine Nische' las sich als 'davor')
            grund_ = "etwas steht davor" if davor else ("keine Nische" if keine_nische else "hinter/unter einem Vorbau ohne deutliche Nische")
            br.append(dict(kasten=[q["u0"], q["u1"], q["z0"], q["z1"]], sicher=round(gu, 2), ring=round(ri, 2), hinten=round(hi, 2), vorn=round(vo, 2), wand_bezug=round(bez, 3), wand_fassade=round(float(ww), 3),
                           urteil=f"VERWORFEN: {grund_}" if weg else (f"bleibt (kein Urteil: {klein})" if klein else ("bleibt" if ri >= a.ring_min else "bleibt (Sweep ringsum unsicher - kein Urteil)"))))
            if not weg: neu.append(q)
        for e in (E.get(fid) or {}).get("elemente", []):
            if e.get("klasse") != "fenster" or e.get("stimmen", 0) < 2: continue
            b = (e["u0"], e["u1"], e["z0"], e["z1"])
            if any(min(b[1], q["u1"]) > max(b[0], q["u0"]) and min(b[3], q["z1"]) > max(b[2], q["z0"]) for q in F["fenster"] + neu): continue
            gu, hi, vo, ri = anteile(npz, ww, b)
            if gu >= a.min_gut and ri >= a.ring_min and hi >= a.hinten_neu and vo < a.vorn_max:
                neu.append(dict(u0=round(b[0], 3), u1=round(b[1], 3), z0=round(b[2], 3), z1=round(b[3], 3), teiler=[], kaempfer=None, scheiben=1, stimmen_min=e.get("stimmen"), sprossen=[],
                                quelle="fenster_tiefe_tor: Erkennerkasten unter der Stimmenschwelle, Nische im Ebenen-Sweep belegt"))
                br.append(dict(kasten=[round(x, 2) for x in b], sicher=round(gu, 2), hinten=round(hi, 2), vorn=round(vo, 2), stimmen=e.get("stimmen"), urteil="ERGAENZT: Nische belegt"))
        F["fenster"] = neu; F[MARKE] = "fenster_tiefe_tor"; bericht[fid] = br
        for r in br:
            if not r["urteil"].startswith("bleibt") or "kein Urteil" in r["urteil"]: print(f"{fid}: {r['urteil']}  u {r['kasten'][0]:.2f}..{r['kasten'][1]:.2f} z {r['kasten'][2]:.2f}..{r['kasten'][3]:.2f}  (hinten {r['hinten'] * 100:.0f} %, vorn {r['vorn'] * 100:.0f} %)")
    json.dump(J, open(a.fenster, "w"), indent=1); json.dump(bericht, open(a.fenster[:-5].replace("fenster_auto", "fenster_tiefe_tor") + ".json", "w"), indent=1)
    print(f"-> {a.fenster}: " + ", ".join(f"{k} {len(v['fenster'])}" for k, v in J.items() if isinstance(v, dict) and "fenster" in v)); return 0


if __name__ == "__main__": sys.exit(main())
