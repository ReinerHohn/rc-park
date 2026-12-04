#!/usr/bin/env python3
"""bauteil_korrektur.py - FOTO-KORREKTOR JE BAUTEIL (Kettenstufe 'bauteil_korrektur', 25.11.2026; PLAN_HANDMODELL_IN_KETTE: der Handbau kam weit, weil jemand
das GEBAUTE Bauteil am Foto ansah und korrigierte - die Kette misst und baut, korrigiert aber nie). Synonyme: Nachstellen, Feinabgleich, Parameter gegen Fotos,
automatische Korrektur, foto-fit, Probe-STL, Holdout, Nullkontrolle.
Verwandt/Vorlaeufer: tools/param_suche.py (4.11., ein Generator-Parameter gegen Fotos: Probe-STL je Wert, foto_diff im Pool, feste Bewertungsmaske, Parabel-
Unsicherheit) - hier WIEDERVERWENDET (pool_anlegen, bewerten_viele, parabel, arbeiter_zahl); tools/foto_diff.py (kosten_lr/kosten_param, --bewertung-maske,
--region quader); tools/ebenen_bauplan.py zonen_kameras (Kamerawahl je Zone); tools/tauschtest.py gegenprobe; tools/foto_sweep.py, tools/generator_schleife.py,
tools/qualitaetsstufen.py (BAUTEIL_PARAM-Wege fuer baukasten_gen); tools/param_wolke_fit.py (CMA gegen Wolke). Sackgassen beachtet: freier CMA-Fit ohne Messstart
lief in Rauschen (Doku/projekt/bauteile-kreis/generator.md:43), kosten_param belohnt Zufallskanten (foto_diff 5.11. -> kosten_lr), Holdout + Nullkontrollen
(modelle/RECHERCHE_BESSER_2026-11-25.md Idee 4: Abbruch "Train besser, Holdout nicht" und "Parameter am Rand").

WARUM NICHT param_suche DIREKT: (1) der Kettengenerator (objekt_anlegen.py-Vorlage, modelle/<obj>_gen.py) liest weder BAUTEIL_PARAM noch STL_NAME/ELEMENTE_AUS
- er baut aus den Masslisten audit/*_auto.json (bauteile.vorbauten_aus_json, linien_aus_json, ...) und schreibt fest nach modelle/stl/<obj>_1-87.stl;
param_suche.bauen haette das ECHTE STL ueberschrieben und den Probewert ignoriert. (2) param_suche.fotos_waehlen verlangt buendel_tor/lod2_tor in K-*.json -
Kettenkameras haben das nicht (1122: 0 von 933). Darum hier: Probe-Bau in einer SCHATTENKOPIE (Objektordner mit kopiertem audit/relief, Rest verlinkt, Generator
mit cwd = Schatten) mit EINEM geaenderten Wert in der Massliste; das Objekt bleibt unberuehrt (Waechter: mtime des Objektordners vor/nach jedem Bau).

ABLAUF je Parameter (Massliste-Pfad, z. B. fassaden/0/gruppen/0/kanten_mass/kasten/z_unten):
  Start = MESSWERT der Massliste (nie freier Fit). Fenster = +-K_FENSTER x Mess-Unsicherheit (sd_<k>, <k>_sd, <k>_p10_p90, tauschtest-Toleranz der Stufe; sonst
  ANNAHME FENSTER_ANNAHME_M), Raster 7 Werte (Schritt = 1 Sigma), Parabel um das Minimum. TAUSCHTEST: dieselbe Suche aus einem anderen Startwert (am Vorschlag
  gespiegelt bzw. +-1 Schritt) muss innerhalb max(5 cm, 3 x Unsicherheit) dasselbe finden. Stueckzahlen ('anzahl'): diskrete Kandidaten m-2..m+2 (>= 1).
  Fotos: zonen_kameras (Geometrie der Zone aus der Massliste: o/d/n + u0/u1/z0/z1 des Bauteils) OHNE die Fotos der Tore (bestand.json, neben_details,
  konvergenz_fotosatz, neben_fotos - Lehre 25.11. zirkulaere Messung); abwechselnd nach Rang in SUCHE und HALTE (zurueckgehalten, nie zur Suche benutzt).
  Kosten = foto_diff kosten_lr (Fallback kosten_param) in fester Maske (Silhouetten der Rasterextreme) und Zonenquader (--region quader).
  ANNAHME nur wenn ALLES gilt: Minimum innen und konvex, Tauschtest gruen, auf HALTE-Fotos Gewinn > K_ANNAHME x Standardfehler, Anteil verbesserter Fotos
  >= ANTEIL_MIN, Gewinn > |Nullgewinn| + K_ANNAHME x SE_null, und die NULLKONTROLLE (HALTE mit vertauschten Posen: Bild von Foto i+n/2 an Kamera i) zeigt KEINEN
  eigenen Gewinn. Sonst bleibt der Messwert. Ergebnis je Parameter = Massprotokoll (quelle 'foto-fit', Fotos, Unsicherheit, vorher/nachher) in
  audit/bauteil_korrektur.json + Block 'tauschtest' (tools/tauschtest.py MESS_STUFEN 'bauteil_korrektur').
  --uebernehmen: angenommene Werte in die Massliste (Sicherung <datei>.vor_bauteil_korrektur, Liste 'foto_korrektur' an der Wurzel der Massliste) - nie still.
NICHT KORRIGIERBAR (Bericht 'nicht_korrigierbar'): Werte ohne Zone im Pfad, Stueckzahlen als Liste (pfosten[]), Hoehenfelder/Listen, Statistikfelder;
Parameter, deren Probe-STL bitgleich zum Start ist (Baustein liest den Wert nicht = 'wirkungslos').
Aufruf (Kette, nach dem Bau; GPU fuer foto_diff, venv-seg):
  bauteil_korrektur.py modelle/<obj>/objekt.json --kam <daten>/kanten/kam.json [--massliste audit/vorbauten_auto.json ...] [--nur REGEX] [--max-param 12]
      [--fotos 16] [--uebernehmen] [--aus DIR] [--cpu] [--trocken]
rc 0 = mind. eine Korrektur angenommen (mit --uebernehmen eingetragen), 2 = keine angenommen (Messwerte bleiben), 3 = nichts korrigierbar, 1 = Absturz.
Test: tools/test_bauteil_korrektur.py (synthetisch, CPU: verstellter Wert zurueck, Rauschen/vertauschte Posen -> keine Annahme, Startwert-Tausch gleich).
"""
import sys, os, json, re, glob, time, shutil, hashlib, argparse, subprocess
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER); sys.path.insert(0, HIER)
import tauschtest as TT

K_FENSTER = 3.0            # halbes Suchfenster in Mess-Unsicherheiten (3 Sigma, Definitionsgroesse)
K_ANNAHME = 3.0            # Annahme nur > 3 Standardfehler auf den Halte-Fotos (3-Sigma; bewusst NICHT k=2 des Bestand-Tors - andere Schwelle als das Tor)
ANTEIL_MIN = 0.75          # Anteil Halte-Fotos, die sich verbessern muessen (Vorzeichentest: 4 von 4 / 6 von 8 ~ p < 0,15 je Richtung)
FENSTER_ANNAHME_M = 0.10   # ANNAHME Mess-Unsicherheit, wenn die Massliste keine nennt (Kantentiefe streut 0,1-0,15 m je Punkt, tauschtest TOL_MIN-Kommentar)
FENSTER_MIN_M = 0.04       # kleinstes halbes Fenster (unter ~1 Pixel bei 25 m Abstand ist kein Foto-Signal)
N_HALTE_MIN = 4            # mindestens 4 Halte-Fotos, sonst kein Urteil
STUFE = "bauteil_korrektur"

FAMILIEN = (("hoehenlage", re.compile(r"^(z|z_.+|.+_z|z[0-9]|holm_unten|schwelle_oben|z_kopf|z_fuss|scheitel)$")),   # scheitel: Bogenscheitel (04.12., MASS_ZIEL)
            ("breite", re.compile(r"^(breite|u0|u1|b)$")),
            ("ausladung", re.compile(r"^(ausladung|w|tiefe|holm_front|holm_hinten|w_kopf|w_fuss)$")),
            ("querschnitt", re.compile(r"^(t|dicke|r|radius|ra|ri|staerke|d_aussen|d_innen|durchmesser)$")),   # ra/ri: Uhr-Vektorkoerper (Generator baut daraus, 04.12.)
            ("lage", re.compile(r"^(u|uc|u_mitte)$")),
            ("stueckzahl", re.compile(r"^(anzahl|anzahl_.+)$")))
OHNE = {"tauschtest", "schwellen_herleitung", "beleg", "haelften", "tiefenprofil", "linien", "fotos", "koerper", "dach", "foto_korrektur", "wand_ebene", "fotoauftrag",
        "gestalt_quelle", "gestalt_quelle_vor_foto_suche"}   # 04.12.: Herkunftsfelder der Uebernahme (foto_suche.uebernehmen) sind kein Baumass
OHNE_TEIL = ("vorher",)    # Verlaufsfelder der Erkenner (zone_vorher, ...) sind kein Baumass
POSITIV = {"breite", "ausladung", "querschnitt", "stueckzahl"}


# ---------------------------------------------------------------- Parameter aus der Massliste (generisch, kein Objektname)
def _kantenmass(datei, pfad):
    try:
        import bauart_kanten as BA
        return BA.ist_kantenmass(datei, pfad)
    except Exception as e:                                                   # nie still: ohne bauart_kanten gilt die alte Regel (Kasten = Zone)
        print(f"bauteil_korrektur: bauart_kanten.ist_kantenmass nicht verfuegbar ({type(e).__name__}: {e}) - Kastenfelder bleiben Zone", file=sys.stderr); return False


def _zone(kette):
    """Zone eines Bauteils aus den Vorfahren: letzter dict mit o/d/n (Fassadenrahmen) und darunter der ERSTE dict mit u0/u1/z0/z1 (Bauteilkasten)."""
    rahmen = None; kasten = None
    for D in kette:
        if all(k in D for k in ("o", "d", "n")): rahmen = D; kasten = None
        elif rahmen is not None and kasten is None and all(isinstance(D.get(k), (int, float)) for k in ("u0", "u1", "z0", "z1")): kasten = D
        elif rahmen is not None and kasten is None and isinstance(D.get("kasten"), list) and len(D["kasten"]) == 4 and all(isinstance(x, (int, float)) for x in D["kasten"]): kasten = D
    if rahmen is None or kasten is None: return None, None
    w0 = float(rahmen.get("w_wand", 0.0) or 0.0)
    zo = [float(x) for x in kasten["kasten"]] if isinstance(kasten.get("kasten"), list) else [float(kasten[k]) for k in ("u0", "u1", "z0", "z1")]   # kasten [u0,u1,z0,z1] (uhren/oeffnungen_auto)
    return dict(o=list(rahmen["o"])[:2], d=list(rahmen["d"])[:2], n=list(rahmen["n"])[:2], w=w0, zone=zo), kasten


def _unsicherheit(D, k, kette):
    """Mess-Unsicherheit (1 Sigma) eines Werts aus seinen Geschwistern bzw. dem tauschtest-Block der Stufe. -> (sigma, quelle)"""
    for s in (f"sd_{k}", f"{k}_sd", f"{k}_unsicherheit"):
        if isinstance(D.get(s), (int, float)) and D[s] > 0: return float(D[s]), f"Massliste {s}"
    pp = D.get(f"{k}_p10_p90")
    if isinstance(pp, list) and len(pp) == 2 and all(isinstance(x, (int, float)) for x in pp) and pp[1] > pp[0]:
        return (pp[1] - pp[0]) / 2.563, f"Massliste {k}_p10_p90 / 2,563"
    for A in reversed(kette):
        T = A.get("tauschtest") if isinstance(A, dict) else None
        if isinstance(T, dict) and isinstance(T.get(k), dict):
            e = T[k]
            if isinstance(e.get("streuung"), (int, float)) and e["streuung"] > 0: return float(e["streuung"]), f"tauschtest {k}.streuung (Fotohaelften)"
            if isinstance(e.get("toleranz"), (int, float)): return float(e["toleranz"]) / TT.TOL_K, f"tauschtest {k}.toleranz / {TT.TOL_K:g}"
    return None, None


def parameter_kandidaten(J, datei, nur=None):
    """Alle korrigierbaren Zahlen einer Massliste. -> (liste dict(datei, pfad, wert, familie, sigma, sigma_quelle, zone, bauteil), nicht_korrigierbar)"""
    out, nicht = [], []

    def gehe(v, pfad, kette):
        if isinstance(v, dict):
            # 04.12.2026: nur ein VERWORFENES ELEMENT (Flag/Grund) faellt weg. Eine Fassade mit einer LISTE verworfener Erkennungen ('verworfen': [...],
            # uhren_auto f01: Heiligenschein-Kreis) ist nicht verworfen - vorher fiel die ganze Fassade f01 aus (Uhr f01 nie Parameter fuer foto_suche/Rueckrechnung);
            # die Liste selbst ist kein Baumass (Schluessel 'verworfen' uebersprungen).
            vw_ = v.get("verworfen")
            if vw_ and not isinstance(vw_, (list, dict)): return
            for k, x in v.items():
                if k in OHNE or k == "verworfen" or any(t in str(k) for t in OHNE_TEIL): continue
                p = pfad + [k]
                if isinstance(x, (dict, list)): gehe(x, p, kette + [v]); continue
                if isinstance(x, bool) or not isinstance(x, (int, float)): continue
                fam = next((f for f, rx in FAMILIEN if rx.match(k)), None)
                if fam is None: continue
                ps = "/".join(map(str, p))
                if nur and not re.search(nur, ps): continue
                ze, kasten = _zone(kette + [v])
                if ze is None: nicht.append(dict(datei=datei, pfad=ps, grund="keine Zone im Pfad (kein o/d/n + u0/u1/z0/z1) - keine Kamerawahl je Zone")); continue
                # u0/u1/z0/z1 des Bauteilkastens = Zone selbst (Erkennung), kein Bauteilmass - AUSSER der Baustein misst sie als Kante (bauart_kanten.MASS_ZIEL,
                # 04.12.2026: Fenster u0/u1/z0/z1 = Oeffnungskanten, Vorbau u0..z1 = Vorderkanten; sonst wurde das Element nie vollstaendig gemessen)
                if v is kasten and k in ("u0", "u1", "z0", "z1") and not _kantenmass(datei, ps): continue
                if fam == "stueckzahl" and not isinstance(x, int): continue
                s, sq = _unsicherheit(v, k, kette)
                out.append(dict(datei=datei, pfad=ps, wert=x, familie=fam, sigma=s, sigma_quelle=sq, zone=ze,
                                bauteil="/".join(map(str, pfad[:max(1, len(pfad) - 1)]))))
        elif isinstance(v, list):
            if v and all(isinstance(e, dict) and isinstance(e.get("u"), (int, float)) for e in v) and pfad and re.search(r"pfosten|stuetze|saeule", str(pfad[-1])):
                nicht.append(dict(datei=datei, pfad="/".join(map(str, pfad)), grund=f"Stueckzahl als Liste ({len(v)} Eintraege mit eigener Lage) - Zahl aendern hiesse Lagen erfinden; nur Lage je Eintrag korrigierbar"))
            for i, e in enumerate(v):
                if isinstance(e, (dict, list)): gehe(e, pfad + [i], kette)
    gehe(J, [], [])
    return out, nicht


def pfad_holen(J, ps):
    v = J
    for t in ps.split("/"): v = v[int(t)] if isinstance(v, list) else v[t]
    return v


def pfad_setzen(J, ps, wert):
    t = ps.split("/"); v = J
    for x in t[:-1]: v = v[int(x)] if isinstance(v, list) else v[x]
    v[int(t[-1]) if isinstance(v, list) else t[-1]] = wert


# ---------------------------------------------------------------- Raster, Entscheidung (rein, ohne Bau - im Test direkt geprueft)
def raster(p):
    """Rasterfunktion eines Parameters. -> (wert(k) oder None, schritt, haupt-ks, sigma, sigma_quelle). Stetig: halbes Fenster = K_FENSTER x sigma, Schritt = sigma
    (Haupt k = -3..3); Stueckzahl: Schritt 1, Haupt k = -2..2. Gueltigkeits-Guard: Masse bleiben positiv, Stueckzahl >= 1 (kein Multiplikator)."""
    m = p["wert"]
    if p["familie"] == "stueckzahl":
        return (lambda k: m + k if m + k >= 1 else None), 1, list(range(-2, 3)), None, "Stueckzahl: diskrete Kandidaten"
    s, sq = (p["sigma"], p["sigma_quelle"]) if p.get("sigma") else (FENSTER_ANNAHME_M, f"ANNAHME {FENSTER_ANNAHME_M} m (Massliste nennt keine Unsicherheit)")
    halb = max(FENSTER_MIN_M, K_FENSTER * s); st = halb / 3.0; pos = p["familie"] in POSITIV and m > 0
    return (lambda k: (lambda v: None if (pos and v <= 0) else v)(round(m + k * st, 4))), st, list(range(-3, 4)), s, sq


def bestes(werte, kosten, ks, diskret):
    """Minimum auf den Rasterpunkten ks (Mittel ueber die gemeinsamen Fotos). -> (wert, zustand, unsicherheit_kruemmung)"""
    ks = [k for k in ks if k in werte and kosten.get(werte[k])]
    if len(ks) < 3: return None, "zu wenige gueltige Rasterwerte", None
    ge = sorted(set.intersection(*[set(kosten[werte[k]]) for k in ks]))
    if len(ge) < 2: return None, "zu wenige gemeinsame Fotos", None
    xs = np.array([werte[k] for k in ks], float); ys = np.array([np.mean([kosten[werte[k]][f] for f in ge]) for k in ks])
    i = int(np.argmin(ys))
    if diskret: return (werte[ks[i]], "am Rand" if i in (0, len(ks) - 1) else "ok", None)
    import param_suche as PS
    xm, u, z = PS.parabel(xs, ys)
    return (round(float(np.clip(xm, xs.min(), xs.max())), 4), z, u)


def gepaart(a, b):
    """Gewinn je Foto d = a - b (a = Kosten Messwert, b = Kosten Vorschlag) -> dict(n, gewinn, se, anteil)."""
    ge = sorted(set(a) & set(b))
    if not ge: return dict(n=0, gewinn=None, se=None, anteil=None)
    d = np.array([a[f] - b[f] for f in ge], float)
    se = float(d.std(ddof=1) / np.sqrt(len(d))) if len(d) > 1 else float("inf")
    return dict(n=len(d), gewinn=round(float(d.mean()), 6), se=round(se, 6), anteil=round(float((d > 0).mean()), 3))


def urteil(halte, null, tausch_status, zustand, aenderung, schritt):
    """Annahme-Regel (Kopf). -> (angenommen, grund)"""
    if zustand != "ok": return False, f"Suche: {zustand} - Messwert bleibt (Minimum nicht innen/konvex = Messung pruefen, nicht weiter suchen)"
    if abs(aenderung) < schritt / 2.0: return False, "Messwert bestaetigt (Minimum innerhalb eines halben Schritts)"
    if tausch_status != "gruen": return False, f"Tauschtest {tausch_status}: Ergebnis haengt am Startwert"
    if halte["n"] < N_HALTE_MIN: return False, f"nur {halte['n']} Halte-Fotos < {N_HALTE_MIN}"
    if null is None or not null.get("n"): return False, "Nullkontrolle (vertauschte Posen) nicht rechenbar - keine Annahme"
    g, se, an = halte["gewinn"], halte["se"], halte["anteil"]
    g0, se0, an0 = null["gewinn"], null["se"], null["anteil"]
    if g0 > K_ANNAHME * se0 and an0 >= ANTEIL_MIN: return False, f"NULLKONTROLLE schlaegt an (vertauschte Posen Gewinn {g0:+.4f} +-{se0:.4f}) - Kosten reagieren ohne Fotobezug"
    if not (g > K_ANNAHME * se): return False, f"Halte-Fotos: Gewinn {g:+.4f} nicht > {K_ANNAHME:g} x SE {se:.4f} (Rauschen)"
    if an < ANTEIL_MIN: return False, f"Halte-Fotos: nur {an:.0%} verbessert < {ANTEIL_MIN:.0%}"
    if not (g > abs(g0) + K_ANNAHME * se0): return False, f"Halte-Gewinn {g:+.4f} nicht deutlich ueber dem Nullgewinn {g0:+.4f} (+{K_ANNAHME:g} x {se0:.4f})"
    return True, f"Halte-Fotos: Gewinn {g:+.4f} = {g / max(se, 1e-12):.1f} SE, {an:.0%} verbessert; Nullkontrolle {g0:+.4f}"


def null_paare(fotos, groesse=None):
    """Vertauschte Posen: Kamera von Foto i bekommt das Bild von Foto i + n/2 (gleiche Bildgroesse, sonst kein Paar). -> {kamera_foto: bild_foto}"""
    n = len(fotos); P = {}
    for i, f in enumerate(fotos):
        for j in range(n // 2, n // 2 + n):
            g = fotos[(i + j) % n]
            if g != f and (groesse is None or groesse(f) == groesse(g)): P[f] = g; break
    return P


def korrigiere(p, B, suche, halte):
    """Ein Parameter: Raster auf SUCHE, Tauschtest (Startwert getauscht), HALTE + Nullkontrolle. B = Kostenquelle mit wirkung(lo, hi, m) -> bool,
    bereit(lo, hi, fotos) (feste Masken), kosten(werte, fotos, tausch=None) -> {wert: {foto: kosten}}, null_paare(fotos). -> Massprotokoll-Eintrag"""
    wf, st, ks, s, sq = raster(p); m = p["wert"]; diskret = p["familie"] == "stueckzahl"; r = max(ks)
    W = {k: wf(k) for k in ks if wf(k) is not None}
    e = dict(id=f"KORR-{p['datei'].replace('/', '_')}-{p['pfad'].replace('/', '.')}", name=f"{p['familie']} {p['pfad']}", quelle="foto-fit", datei=p["datei"], pfad=p["pfad"],
             familie=p["familie"], wert_vorher=m, wert_nachher=m, vorschlag=None, angenommen=False, unsicherheit_mess=s, unsicherheit_quelle=sq,
             fenster=[min(W.values()), max(W.values())] if W else None, schritt=st, fotos_suche=list(suche), fotos_halte=list(halte), zone=p.get("zone"))
    if 0 not in W or len(W) < 4: e["grund"] = "Raster ungueltig (Guard: Werte <= 0 bzw. Stueckzahl < 1)"; return e
    lo, hi = W[min(W)], W[max(W)]
    if not B.wirkung(lo, hi, m): e.update(grund="wirkungslos: Probe-STL der Fensterraender gleich dem Start (Baustein liest den Wert nicht)", wirkungslos=True); return e
    B.bereit(lo, hi, list(suche) + list(halte))                                                   # feste Maske aus dem HAUPTfenster (auch fuer den Tauschtest)
    K = B.kosten(sorted(set(W.values())), list(suche))
    v_h, z_h, u_h = bestes(W, K, ks, diskret)
    ge = sorted(set.intersection(*[set(K[w]) for w in K if K[w]])) if any(K.values()) else []
    jf = {f: float(min((w for w in K if f in K[w]), key=lambda w: K[w][f])) for f in ge}
    streu = float(np.std(list(jf.values()))) if jf else None
    e.update(vorschlag=v_h, zustand=z_h, unsicherheit_kruemmung=u_h, streuung_fotos=None if streu is None else round(streu, 4), je_foto_minimum=jf,
             kosten_suche={f"{w:+.4f}": (None if not K.get(w) else round(float(np.mean([K[w][f] for f in ge if f in K[w]] or [np.nan])), 6)) for w in sorted(K)})
    if v_h is None: e["grund"] = f"Suche: {z_h}"; return e
    # TAUSCHTEST (Lehre 25.11. zirkulaere Messung): dieselbe Suche aus einem ANDEREN Startwert. Vorschlag != Messwert: Start am Vorschlag gespiegelt (2 x Vorschlag - Messwert,
    # das Fenster enthaelt den Vorschlag wieder, eine zum Start hin gezogene Suche landet dann woanders); Vorschlag = Messwert: Start je einen Schritt links/rechts.
    kb = int(round((v_h - m) / st)); starts = {"start_gespiegelt": 2 * kb} if kb else {"start_minus_1_schritt": -1, "start_plus_1_schritt": 1}; gp = {}
    for nm, k0 in starts.items():
        W2 = {k: wf(k) for k in range(k0 - r, k0 + r + 1) if wf(k) is not None}
        K2 = B.kosten(sorted(set(W2.values())), list(suche)); K2.update({w: c for w, c in K.items() if w not in K2})
        v2, z2, _ = bestes(W2, K2, list(range(k0 - r, k0 + r + 1)), diskret)
        gp[nm] = dict(wert=v2, prueft_primaer=True, art="eingabe", start=wf(k0), grund=None if v2 is not None and z2 == "ok" else z2)
        if z2 != "ok": gp[nm]["wert"] = None                                                         # Rand/flach aus dem anderen Start = nicht bestaetigt
    sig_t = max([x for x in (u_h, streu, s) if x is not None] or [0.0])
    tt = TT.gegenprobe(STUFE, f"{p['datei']}:{p['pfad']}", v_h, gp, streuung=None if diskret else sig_t, tol_min=0.5 if diskret else TT.TOL_MIN, k=0.0 if diskret else TT.TOL_K,
                       einheit="Stueck" if diskret else "m", quelle_tol="Stueckzahl: gleiche Zahl" if diskret else None)
    e["tauschtest"] = tt
    hal = dict(n=0); nul = None
    if z_h == "ok" and abs(v_h - m) >= st / 2.0 and tt["status"] == "gruen":
        KH = B.kosten([m, v_h], list(halte)); hal = gepaart(KH.get(m, {}), KH.get(v_h, {}))
        P = B.null_paare(list(halte))
        if len(P) >= N_HALTE_MIN:
            KN = B.kosten([m, v_h], sorted(P), tausch=P); nul = gepaart(KN.get(m, {}), KN.get(v_h, {}))
    e["halte"] = hal; e["nullkontrolle"] = nul
    ok, grund = urteil(hal if hal.get("n") else dict(n=0), nul, tt["status"], z_h, v_h - m, st)
    e.update(angenommen=ok, grund=grund, wert_nachher=v_h if ok else m)
    return e


# ---------------------------------------------------------------- Fotos je Zone, ohne Tor-Fotos
def _nr(f):
    f = os.path.basename(str(f)); f = f[2:] if f.startswith("K-") else f
    return os.path.splitext(f)[0] if os.path.splitext(f)[1].lower() in (".jpg", ".jpeg", ".png", ".json", ".tif") else f


def tor_fotos(od, obj):
    """Fotos, mit denen die Tore NACH dem Bau urteilen (Bestand-Tor, Detailansichten, Konvergenz-Fotosatz, Nebeneinander): der Korrektor nimmt sie NICHT."""
    S = set(_nr(f) for f in (obj.get("neben_fotos") or []))

    def sammle(v, k=None):
        if isinstance(v, dict):
            for kk, x in v.items():
                if kk in ("f1", "fotos") and isinstance(x, dict): S.update(_nr(f) for f in x)
                sammle(x, kk)
        elif isinstance(v, list):
            if k == "fotos": S.update(_nr(f) for f in v if isinstance(f, str))
            for x in v: sammle(x, k)
        elif isinstance(v, str) and k == "foto": S.add(_nr(v))
    for q in ("bestand/bestand.json", "audit/neben_details.json", "audit/konvergenz_fotosatz.json"):
        try: sammle(json.load(open(os.path.join(od, q))))
        except Exception: pass
    return S


def fotos_fuer_zone(K, zone, gesperrt, n=16, hat_kamera=lambda nr: True):
    """zonen_kameras (Geometrie, Rang) ohne gesperrte (Tor-)Fotos, abwechselnd SUCHE/HALTE nach Rang. -> (suche, halte, info)"""
    import ebenen_bauplan as EB
    # min_px 120 statt 300 (zonen_kameras ist fuer Wandebenen gebaut): ein 1-m-Fenster in 25-35 m Hoehe hat in den Kettenfotos ~100-200 px Breite - mit 300 px bekam
    # in 1122 (Trockenlauf 25.11.) jedes hohe Fenster 0 Fotos. ANNAHME: 120 px ueber der Bauteilbreite reichen fuer foto_diff (Kappe 0,35 m ~ 40 px)
    zk, info = EB.zonen_kameras(K, zone, n_max=max(4 * n, 60), n_min=8, min_px=120)
    frei = [_nr(f) for f in zk if _nr(f) not in gesperrt and hat_kamera(_nr(f))][:n]
    info = dict(info, gesperrt_tor=sum(1 for f in zk if _nr(f) in gesperrt), frei=len(frei))
    return frei[0::2], frei[1::2], info


# ---------------------------------------------------------------- Kostenquelle: Probe-Bau in Schattenkopie + foto_diff (param_suche-Pool)
def _mtime_baum(d, tiefe=2):
    t = 0.0
    for w, ds, fs in os.walk(d):
        if w[len(d):].count(os.sep) >= tiefe: ds[:] = []
        for f in fs:
            try: t = max(t, os.lstat(os.path.join(w, f)).st_mtime)
            except OSError: pass
    return t


def schatten_anlegen(od, gen_rel, T, kopie=("audit", "relief"), root=ROOT):
    """Schattenwurzel T wie ROOT: alles verlinkt ausser modelle/<obj>/ (Dateien + audit/relief KOPIERT, uebrige Unterordner verlinkt), Generator kopiert, stl/ leer."""
    ob = os.path.basename(od); gen = os.path.basename(gen_rel); os.makedirs(os.path.join(T, "modelle", "stl"), exist_ok=True)
    for e in os.listdir(root):
        if e in ("modelle", ".git") or os.path.lexists(os.path.join(T, e)): continue
        os.symlink(os.path.join(root, e), os.path.join(T, e))
    MD = os.path.join(root, "modelle")
    for e in os.listdir(MD):
        if e in (ob, gen, "stl") or os.path.lexists(os.path.join(T, "modelle", e)): continue
        os.symlink(os.path.join(MD, e), os.path.join(T, "modelle", e))
    shutil.copy2(os.path.join(root, gen_rel), os.path.join(T, "modelle", gen))
    oT = os.path.join(T, "modelle", ob); os.makedirs(oT, exist_ok=True)
    for e in os.listdir(od):
        s, z = os.path.join(od, e), os.path.join(oT, e)
        if os.path.lexists(z): continue
        if os.path.isdir(s) and not os.path.islink(s): shutil.copytree(s, z, symlinks=True) if e in kopie else os.symlink(s, z)
        elif os.path.isfile(s): shutil.copy2(s, z)
    return oT


class FotoDiffKosten:
    """Echte Kostenquelle (Kette). Probe-STL je Wert aus dem Kettengenerator in einer Schattenkopie; foto_diff je (Wert x Foto) im param_suche-Pool."""

    def __init__(self, objp, aus, n_bau=2, schluessel="kosten_lr", fd_extra=(), root=ROOT):
        import param_suche as PS
        self.PS = PS; self.objp = objp; self.obj = json.load(open(objp)); self.od = os.path.dirname(objp); self.aus = aus; self.schluessel = schluessel
        self.gen_rel = next(t for t in self.obj["generator"].split() if t.endswith(".py")); self.cmd = self.obj["generator"].replace("~", os.path.expanduser("~"))
        self.slots = []; self.n_bau = max(1, n_bau); self.datei = None; self.pfad = None; self.stl = {}; self.masken = None; self.box = None; self.pool = None
        self.fd_extra = list(fd_extra); self.cache = {}
        for i in range(self.n_bau):
            T = os.path.join(aus, f"schatten{i}"); schatten_anlegen(self.od, self.gen_rel, T, root=root); self.slots.append(T)
        self.root = root
        import queue; self.frei = queue.Queue(); [self.frei.put(T) for T in self.slots]

    def parameter(self, p):
        """Neuer Parameter: Probe-STLs/Masken/Cache verwerfen, Zonenquader setzen."""
        for s in self.stl.values():
            if s:
                try: os.remove(s)
                except OSError: pass
                shutil.rmtree(s + ".audit", ignore_errors=True)
        self.datei, self.pfad, self.stl, self.masken, self.cache = p["datei"], p["pfad"], {}, None, {}
        z = p["zone"]; o, d, n = (np.array(z[k], float) for k in ("o", "d", "n")); u0, u1, z0, z1 = z["zone"]
        J = json.load(open(os.path.join(self.od, p["datei"]))); wmax = 2.5
        try:
            G = pfad_holen(J, p["bauteil"]); ws = [float(v) for k, v in (G.items() if isinstance(G, dict) else []) if k in ("ausladung", "w") and isinstance(v, (int, float))]
            wmax = max(ws) + 0.5 if ws else wmax
        except Exception: pass
        E = np.array([[o[0] + u * d[0] + w * n[0], o[1] + u * d[1] + w * n[1], zz] for u in (u0, u1) for w in (z["w"] - 0.5, z["w"] + wmax) for zz in (z0 - 0.3, z1 + 0.3)])
        self.box = ",".join(f"{x:.3f}" for x in list(E.min(0)) + list(E.max(0)))   # ANNAHME: Zonenrahmen (Fassade o/d/n) = Modellrahmen von foto_diff (STL bleibt im Rahmen, objekt_anlegen 15.11.)

    def _bau(self, wert):
        T = self.frei.get()
        try:
            ob = os.path.basename(self.od); mp = os.path.join(T, "modelle", ob, self.datei); orig = os.path.join(self.od, self.datei)
            J = json.load(open(orig)); pfad_setzen(J, self.pfad, wert); json.dump(J, open(mp, "w"), indent=1, ensure_ascii=False)
            t0 = time.time(); m0 = _mtime_baum(self.od)
            try: r = subprocess.run(["bash", "-c", self.cmd], cwd=T, env=dict(os.environ, RCPARK_NUR_BAUEN="1"), capture_output=True, text=True, timeout=3600)
            except subprocess.TimeoutExpired: shutil.copy2(orig, mp); print(f"    Bau {self.pfad}={wert}: Zeitueberschreitung 3600 s", flush=True); return None
            shutil.copy2(orig, mp)                                                                    # Schatten-Massliste zurueck auf den Messstand
            if _mtime_baum(self.od) > max(m0, t0): raise SystemExit(f"WAECHTER: Probe-Bau schrieb in {self.od} - Abbruch (Objekt muss unberuehrt bleiben)")
            if r.returncode != 0: print(f"    Bau {self.pfad}={wert}: rc {r.returncode} {(r.stderr or r.stdout)[-200:]}", flush=True); return None
            q = sorted(glob.glob(os.path.join(T, "modelle", "stl", "*.stl")), key=os.path.getmtime)
            if not q: return None
            z = os.path.join(self.aus, f"probe_{hashlib.md5((self.datei + self.pfad).encode()).hexdigest()[:8]}_{wert:+.4f}.stl"); shutil.move(q[-1], z)
            # 03.12.2026 BAUART-KANTEN: Masslisten DIESES Probe-Baus neben das STL (<stl>.audit/), damit die Messung die erwarteten Kanten des gebauten
            # Werts nimmt (teil_fotoform RCPARK_BAUART_KANTEN=an) und nicht die des Startwerts
            za = z + ".audit"; shutil.rmtree(za, ignore_errors=True); os.makedirs(za)
            for q_ in glob.glob(os.path.join(self.od, "audit", "*_auto.json")): shutil.copy2(q_, za)
            if os.path.dirname(self.datei) == "audit": json.dump(J, open(os.path.join(za, os.path.basename(self.datei)), "w"), indent=1, ensure_ascii=False)
            return z
        finally: self.frei.put(T)

    def _baue(self, werte):
        neu = [w for w in werte if w not in self.stl]
        if neu:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(self.n_bau) as ex: self.stl.update(zip(neu, ex.map(self._bau, neu)))

    def wirkung(self, lo, hi, m):
        self._baue([lo, m, hi]); h = {w: (hashlib.sha1(open(self.stl[w], "rb").read()).hexdigest() if self.stl.get(w) else None) for w in (lo, m, hi)}
        return h[m] is not None and (h[lo] != h[m] or h[hi] != h[m])

    def _pool(self, n):
        if self.pool is None: self.pool = self.PS.pool_anlegen(n)
        return self.pool

    def bereit(self, lo, hi, fotos):
        """Feste Bewertungsmaske je Foto = Vereinigung der Silhouetten der Fensterraender (wie param_suche, 4.11.)."""
        import cv2
        self._baue([lo, hi]); md = os.path.join(self.aus, "masken"); shutil.rmtree(md, ignore_errors=True); os.makedirs(md)
        stls = {w: self.stl[w] for w in (lo, hi) if self.stl.get(w)}
        self.PS.bewerten_viele(self._pool(len(stls) * len(fotos)), self.objp, fotos, stls, lambda w, nr: os.path.join(self.aus, "fd_maske", f"{w:+.4f}", nr), None, self.fd_extra,
                               maske_aus_fn=lambda w, nr: os.path.join(md, f"{nr}_{w:+.4f}.png"))
        for nr in fotos:
            ms = [cv2.imread(os.path.join(md, f"{nr}_{w:+.4f}.png"), cv2.IMREAD_GRAYSCALE) for w in stls]; ms = [x for x in ms if x is not None]
            if ms: cv2.imwrite(os.path.join(md, f"{nr}.png"), np.maximum.reduce(ms))
        self.masken = md

    def null_paare(self, fotos):
        def gr(nr):
            try: return tuple(json.load(open(os.path.join(self.od, "messprotokoll", f"K-{nr}.json")))["kamera"]["bild"])
            except Exception: return None
        return null_paare(fotos, gr)

    def kosten(self, werte, fotos, tausch=None):
        self._baue(werte); stls = {w: self.stl[w] for w in werte if self.stl.get(w)}; out = {w: {} for w in werte}
        bilder = None; tag = "echt"
        if tausch:
            bilder = os.path.join(self.aus, "null_bilder"); shutil.rmtree(bilder, ignore_errors=True); os.makedirs(bilder); tag = "null"
            for f, g in tausch.items():
                q = (glob.glob(os.path.join(self.root, self.obj["fotos_dir"], g + "_*")) or glob.glob(os.path.join(self.root, self.obj["fotos_dir"], g + ".*")))   # wie foto_diff.py:462
                if q: os.symlink(os.path.abspath(q[0]), os.path.join(bilder, f"{f}.jpg"))
            fotos = [f for f in fotos if os.path.lexists(os.path.join(bilder, f"{f}.jpg"))]
        offen = {w: s for w, s in stls.items() if any((w, f, tag) not in self.cache for f in fotos)}
        if offen and fotos:
            ex = self.fd_extra + ["--region", "quader", "--region-box", self.box]
            k = self.PS.bewerten_viele(self._pool(len(offen) * len(fotos)), self.objp, fotos, offen, lambda w, nr: os.path.join(self.aus, f"fd_{tag}", f"{w:+.4f}", nr), bilder, ex,
                                       masken=self.masken, schluessel=self.schluessel)
            for w, kk in k.items():
                for f in fotos: self.cache[(w, f, tag)] = kk.get(f)
        for w in stls:
            for f in fotos:
                c = self.cache.get((w, f, tag))
                if c is not None: out[w][f] = c
        return out

    def ende(self):
        if self.pool is not None: self.pool.close(); self.pool.join()
        shutil.rmtree(self.PS.PUNKTE_DIR, ignore_errors=True)


# ---------------------------------------------------------------- Uebernahme (nie still)
def uebernehmen(od, protokolle):
    """Angenommene Werte in die Masslisten schreiben: Sicherung <datei>.vor_bauteil_korrektur (einmal je Lauf), Liste 'foto_korrektur' an der Wurzel. -> Anzahl"""
    n = 0
    for datei in sorted({e["datei"] for e in protokolle if e.get("angenommen")}):
        p = os.path.join(od, datei); J = json.load(open(p)); shutil.copy2(p, p + ".vor_bauteil_korrektur")
        for e in protokolle:
            if e.get("angenommen") and e["datei"] == datei:
                pfad_setzen(J, e["pfad"], e["wert_nachher"]); n += 1
                J.setdefault("foto_korrektur", []).append({k: e.get(k) for k in ("id", "pfad", "wert_vorher", "wert_nachher", "unsicherheit_kruemmung", "streuung_fotos", "grund", "quelle", "fotos_suche", "fotos_halte")})
        json.dump(J, open(p, "w"), indent=1, ensure_ascii=False)
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--kam", required=True, help="<daten>/kanten/kam.json (SfM-Kameras der Kette)")
    ap.add_argument("--massliste", action="append", help="relativ zum Objektordner; Standard alle audit/*_auto.json"); ap.add_argument("--nur", help="Regex auf den Massliste-Pfad")
    ap.add_argument("--max-param", type=int, default=12); ap.add_argument("--fotos", type=int, default=16); ap.add_argument("--aus"); ap.add_argument("--n-bau", type=int, default=2)
    ap.add_argument("--uebernehmen", action="store_true"); ap.add_argument("--cpu", action="store_true"); ap.add_argument("--trocken", action="store_true", help="nur Parameter + Fotos auflisten")
    ap.add_argument("--schluessel", default="kosten_lr"); a = ap.parse_args(argv)
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); obj = json.load(open(objp)); t0 = time.time()
    if not a.cpu: os.environ["FD_GPU"] = "1"; os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    K = json.load(open(a.kam)); gesperrt = tor_fotos(od, obj)
    dateien = a.massliste or sorted(os.path.relpath(p, od) for p in glob.glob(os.path.join(od, "audit", "*_auto.json")))
    P, nicht = [], []
    for d in dateien:
        try: J = json.load(open(os.path.join(od, d)))
        except Exception as ex: nicht.append(dict(datei=d, grund=f"nicht lesbar: {ex}")); continue
        p_, n_ = parameter_kandidaten(J, d, a.nur); P += p_; nicht += n_
    rang = {f: i for i, (f, _) in enumerate(FAMILIEN)}
    P.sort(key=lambda p: (p.get("sigma") is None, rang[p["familie"]], p["datei"], p["pfad"]))
    print(f"bauteil_korrektur: {len(P)} Parameter in {len(dateien)} Masslisten ({len(nicht)} nicht korrigierbar), Tor-Fotos gesperrt {len(gesperrt)}; bearbeite {min(len(P), a.max_param)}", flush=True)
    aus = a.aus or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od), "bauteil_korrektur"); os.makedirs(aus, exist_ok=True)
    hat_k = lambda nr: os.path.exists(os.path.join(od, "messprotokoll", f"K-{nr}.json"))
    B = None if a.trocken else FotoDiffKosten(objp, aus, n_bau=a.n_bau, schluessel=a.schluessel)
    prot = []
    try:
        for p in P[:a.max_param]:
            s, h, info = fotos_fuer_zone(K, p["zone"], gesperrt, a.fotos, hat_k)
            print(f"  {p['datei']}:{p['pfad']} = {p['wert']} ({p['familie']}, sigma {p.get('sigma')} {p.get('sigma_quelle') or 'ANNAHME'}): Suche {len(s)}, Halte {len(h)} Fotos [{time.time() - t0:.0f} s]", flush=True)
            if len(s) < 3 or len(h) < N_HALTE_MIN:
                prot.append(dict(datei=p["datei"], pfad=p["pfad"], wert_vorher=p["wert"], wert_nachher=p["wert"], angenommen=False, quelle="foto-fit", kamerawahl=info,
                                 grund=f"zu wenige freie Zonenfotos (Suche {len(s)}, Halte {len(h)}; Tor-Fotos gesperrt {info.get('gesperrt_tor')})")); continue
            if a.trocken: prot.append(dict(datei=p["datei"], pfad=p["pfad"], wert_vorher=p["wert"], fotos_suche=s, fotos_halte=h, kamerawahl=info, trocken=True)); continue
            B.parameter(p); e = korrigiere(p, B, s, h); e["kamerawahl"] = info; prot.append(e)
            print(f"    -> {'ANGENOMMEN ' + str(e['wert_vorher']) + ' -> ' + str(e['wert_nachher']) if e['angenommen'] else 'bleibt ' + str(e['wert_vorher'])}: {e.get('grund')}", flush=True)
    finally:
        if B is not None: B.ende()
    tt = {f"{e['datei']}:{e['pfad']}": e["tauschtest"] for e in prot if e.get("tauschtest")}
    n_an = sum(1 for e in prot if e.get("angenommen")); n_ue = uebernehmen(od, prot) if (a.uebernehmen and n_an) else 0
    import collections
    nk = dict(anzahl=len(nicht), je_grund=dict(collections.Counter(x["grund"].split(" (")[0] for x in nicht)), beispiele=nicht[:40])
    R = dict(zeit=time.strftime("%Y-%m-%d %H:%M:%S"), stufe=STUFE, sekunden=round(time.time() - t0), protokolle=prot, nicht_korrigierbar=nk, ohne_bearbeitung=[f"{p['datei']}:{p['pfad']}" for p in P[a.max_param:]], tauschtest=tt,
             angenommen=n_an, uebernommen=n_ue, tor_fotos_gesperrt=sorted(gesperrt), schwellen=dict(K_FENSTER=K_FENSTER, K_ANNAHME=K_ANNAHME, ANTEIL_MIN=ANTEIL_MIN,
             FENSTER_ANNAHME_M=FENSTER_ANNAHME_M, FENSTER_MIN_M=FENSTER_MIN_M, N_HALTE_MIN=N_HALTE_MIN), kosten=a.schluessel,
             regel="Start = Messwert; Annahme nur bei Gewinn auf Halte-Fotos > 3 SE, >= 75 % verbessert, Tauschtest gruen, Nullkontrolle (vertauschte Posen) ohne Gewinn")
    if not a.trocken:
        ad = os.path.join(od, "audit"); os.makedirs(ad, exist_ok=True); json.dump(R, open(os.path.join(ad, "bauteil_korrektur.json"), "w"), indent=1, ensure_ascii=False)
    else: print(json.dumps(R, ensure_ascii=False)[:3000])
    print(f"ERGEBNIS bauteil_korrektur: {n_an} von {len(prot)} angenommen, {n_ue} uebernommen ({round(time.time() - t0)} s)", flush=True)
    return 3 if not P else 0 if n_an else 2


if __name__ == "__main__":
    try: sys.exit(main())
    except SystemExit: raise
    except Exception:
        import traceback; traceback.print_exc(); sys.exit(1)
