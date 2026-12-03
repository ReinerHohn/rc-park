#!/usr/bin/env python3
"""schleife_vorhersage.py - VORHERSAGEKRAFT der Synthetik (Interview 02.12.2026: Ziel der Schleife Synthetik <-> Realitaet =
"Synthetik sagt fuer jede Methodenaenderung richtig voraus, ob sie echt besser oder schlechter wird", Rangkorrelation >= 0,8 ueber >= 5 Varianten;
Vorbild SRCC, Kadian et al. 2019, https://arxiv.org/abs/1912.06321).

Beide Welten werden GLEICH bewertet (Einpflanz-Test, tests/schleife_einpflanzen.py):
  Referenzmodell (echt: V3 bzw. Bestand; synthetisch: richtiges Modell) und eingepflanztes Modell (bekannte Kantenverschiebungen in einzelnen Zonen)
  werden an denselben Fotos gemessen und mit rueckprojektion.bauteile beurteilt (die eine Auswertung von Toren und Pruefsatz).
  Treffer   = eingepflanzte Zone meldet die erwartete Richtung ('zu klein'/'zu gross'), die die Referenz dort NICHT meldet.
  Falsch    = unveraenderte Zone (Zonen-Teil gleich) meldet einen Befund, den die Referenz nicht hat.
  Punktzahl = Trefferquote - Falschquote.
Varianten = Urteilsschalter (keine Neumessung noetig): VARIANTEN unten. Synthetik = geeichte Welt (Mauerwerk + Lage 0,1 Grad + Bautoleranz 0,02 m,
tests/synth_realismus.py Runde 4) mit Mehrteil-Fassade (>= 5 Zonen je Foto, damit das Nullniveau wie echt wirkt).
ANNAHME: Gute-Foto-Wahl synthetisch ueber px_je_m (naechste 3 von 5 Standpunkten -9..9 m, 0/+-24 Grad = 3 Blickrichtungen wie MIN_RICHTUNGEN).
Aufruf: tools/py tests/schleife_vorhersage.py [--echt <ein.json>...] [--aus J]
  ein.json = {"ref": mess_V3.json, "ein": mess_EIN.json, "wahrheit": EIN.stl.json, "teile_ref": dir, "teile_ein": dir}  (Teile-Ordner fuer 'unveraendert')
Ohne --echt: nur Synthetik (Punktzahl je Variante).
03.12.2026 EINPFLANZ-TEST FAIR: Urteilsvarianten 'aussen'/'aussen_roh' (Richtungsurteil nur aus Silhouettenpunkten, kante_signiert d_m_aussen);
Messvariante Kappung: SCHLEIFE_KAPPUNG=an,weich,aus misst die Synthetik je RCPARK_KAPPUNG neu (Namen 'kappung_<k>|<urteil>'), echt Feld "kappung" in
ein.json (Messung mit dieser Kappung); Zonen mit Umriss-Besitzerwechsel (wahrheit[z].umriss.anteil < UMRISS_MIN) zaehlen echt nicht."""
import sys, os, json, hashlib, contextlib
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, "..", "tools"))
import synth_szene as S
import kante_signiert as KS
import rueckprojektion as RP

KLEIN, GROSS = "zu klein", "zu gross"
BEFUNDE = {"zu klein", "zu gross", "erfunden", "fehlt", "form falsch", "loch", "bauart unvollstaendig"}
KLASSE = {KLEIN: {"zu klein", "fehlt", "loch", "bauart unvollstaendig"}, GROSS: {"zu gross", "erfunden"}}   # = tools/test_befund_pruefsatz.py KLEIN/GROSS


# ---- Varianten (Urteilsschalter) ----
def _setzen(**kw):
    alt = {}
    for k, v in kw.items():
        mod, name = k.split(".")
        M = {"RP": RP, "KS": KS}[mod]; alt[k] = getattr(M, name); setattr(M, name, v)
    return alt


VARIANTEN = {
    "standard": {},
    "stueck_befund": {"KS.STUECK_BEFUND": True},
    "null_je_richtung": {"RP.NULL_JE_RICHTUNG": True},
    "form_befund": {"RP.FORM_BEFUND": True},
    "ohne_nullniveau": {"_null": None},
    "druckmass_halb": {"RP.DRUCK_MIN_M": RP.DRUCK_MIN_M / 2},
    "druckmass_doppelt": {"RP.DRUCK_MIN_M": RP.DRUCK_MIN_M * 2},
    "stueck+null_richtung": {"KS.STUECK_BEFUND": True, "RP.NULL_JE_RICHTUNG": True},
    # 03.12.: Streifenverdacht punktweise statt ganze Richtung verwerfen (echte nahe Fotos 0,6-0,98 Anteil) - braucht Messung mit d_m_frei/d_m_roh
    "streifen_punktweise": {"KS.RICHTUNG_FELD": "d_m_frei"},
    "ohne_streifenpruefung": {"KS.RICHTUNG_FELD": "d_m_roh"},
    # 03.12. EINPFLANZ-TEST FAIR: Richtungsurteil nur aus der Silhouette (Aussenrandpunkte); echt mischte je_richtung Innenkanten (rundes Dach innen
    # gegenlaeufig +0,07..+0,09 gegen aussen -0,09 m) - eine Radius-/Hoehenaenderung ist an der Silhouette definiert. Braucht Messung mit d_m_aussen.
    "aussen": {"KS.RICHTUNG_FELD": "d_m_aussen"},
    "aussen_roh": {"KS.RICHTUNG_FELD": "d_m_aussen_roh"},
    # 03.12. VERKUERZUNG (Synthetik T1, kante_signiert.verkuerzung): Richtungsurteil aus d_m_3d (Versatz in der Modellflaeche) bzw. wie bis 03.12. aus d_m
    "verkuerzung_an": {"KS.VERKUERZUNG": "an"},
    "verkuerzung_aus": {"KS.VERKUERZUNG": "aus"},
}
# 03.12. MESSVARIANTEN (wirken nur bei Neumessung): RCPARK_KAPPUNG an/weich/aus (kante_signiert.modell_grenzen). SCHLEIFE_KAPPUNG=an,aus misst die Synthetik
# je Kappung neu; Variantenname 'kappung_<k>|<urteil>' (an = alter Name). Echt: Feld "kappung" in der --echt-Konfiguration (Messung mit dieser Kappung).
def _mess_namen(k, v):
    return v if k == "an" else f"kappung_{k}|{v}"


@contextlib.contextmanager
def variante(name):
    kw = {k: v for k, v in VARIANTEN[name].items() if not k.startswith("_")}; alt = _setzen(**kw)
    try:
        yield VARIANTEN[name].get("_null", "auto")
    finally:
        _setzen(**alt)


def urteile(teile, null):
    U = RP.bauteile(teile, null=null)
    return {z: set(e.get("befunde") or []) & BEFUNDE for z, e in U.items()}


def bewerten(ref, ein, wahr, unveraendert):
    """ref/ein {zone: befunde}, wahr {zone: 'zu klein'|'zu gross'}, unveraendert [zonen] -> dict."""
    K = KLASSE if os.environ.get("SCHLEIFE_D") else {KLEIN: {KLEIN}, GROSS: {GROSS}}  # grob-Modus: Richtung wie Pruefsatz (fehlt/loch = klein)
    tr = [z for z, w in wahr.items() if K[w] & ein.get(z, set()) and not K[w] & ref.get(z, set())]
    nw = [z for z, w in wahr.items() if K[w] & ref.get(z, set())]                   # Referenz meldet es schon -> nicht wertbar
    fa = [z for z in unveraendert if ein.get(z, set()) - ref.get(z, set())]
    n_e = max(1, len(wahr) - len(nw)); n_k = max(1, len(unveraendert))
    return dict(treffer=len(tr), n_ein=len(wahr) - len(nw), nicht_wertbar=nw, falsch=len(fa), falsch_zonen=fa, n_kontrolle=len(unveraendert),
                punkte=round(len(tr) / n_e - len(fa) / n_k, 4), treffer_zonen=tr)


# ---- Synthetik: Mehrteil-Fassade ----
Z0 = 10.0
STAND = (0.0, -4.5, 4.5, -9.0, 9.0)      # Runde 5: 5 Standpunkte auf einer Linie (gute Fotos 3)
# 03.12. Runde 7: echt hat jede Zone im Median 20 Fotos (gute 10, V3 15 Gruppen-Zonen); mit 5 Fotos fehlen nach dem Streifenverdacht die 3 guten Fotos je
# Richtung -> Treffer 2/11 statt echt 10/11. BOGEN: (Winkel Grad, Abstand m) um die Fassadenmitte, Reihenfolge = Gleichstand-Rang der Gute-Foto-Wahl.
BOGEN = ((0, 10), (-25, 10), (25, 10), (-12, 10), (12, 10), (-38, 10), (38, 10), (-30, 14), (-5, 14), (20, 14), (32, 14), (-18, 14))


def fassade():
    P = [S.poly([(-3.2, -2.6, Z0), (3.2, -2.6, Z0), (3.2, 3.4, Z0), (-3.2, 3.4, Z0)], 170, "wand")]
    P += S.quader_offen(-2.6, 2.6, 1.8, 2.15, Z0 - 0.15, Z0, 205, "band", ohne=("hinten",))
    P += S.quader_offen(-2.2, -0.9, -2.2, -0.9, Z0 - 0.4, Z0, 140, "vorbau", ohne=("hinten",))
    P += S.quader_offen(0.5, 1.6, 0.1, 1.2, Z0 - 0.06, Z0, 95, "uhr", ohne=("hinten",))
    P += S.quader_offen(-2.95, -2.65, -2.6, 1.8, Z0 - 0.12, Z0, 190, "pfeiler_l", ohne=("hinten",))
    P += S.quader_offen(2.65, 2.95, -2.6, 1.8, Z0 - 0.12, Z0, 190, "pfeiler_r", ohne=("hinten",))
    P += S.quader_offen(-0.5, 0.3, -1.6, -0.4, Z0 - 0.2, Z0, 120, "kasten", ohne=("hinten",))
    P += S.quader_offen(-1.0, 1.0, 2.5, 3.1, Z0 - 0.25, Z0, 215, "aufsatz", ohne=("hinten",))
    return P


def einpflanzen(polys, teil, d):
    """Kanten des Teils in der Flaechenebene um d nach aussen (+ = Modell groesser), je Achse."""
    A = np.concatenate([p["P"] for p in polys if p["teil"] == teil]); c = A.mean(0); h = np.ptp(A, 0) / 2
    s = np.maximum(np.array([(h[0] + d) / h[0], (h[1] + d) / h[1], 1.0]), 0.25); out = []   # Guard: grob-Modus schrumpft nie unter 1/4 (nie degeneriert)
    for p in polys:
        q = dict(p)
        if p["teil"] == teil: q["P"] = c + (p["P"] - c) * s
        out.append(q)
    return out


def _standorte():
    # 03.12. Runde 11: SCHLEIFE_HOEHE=<m> Standpunkte so weit UNTER der Fassadenmitte (echt: Zonen 18-38 m hoch, Fotos von der Strasse -> Unterseiten
    # und Ueberstaende im Blick; die echten 'zu gross'-Falschmeldungen sitzen an beschatteten Unterseiten). Standard 0 = wie bisher.
    y = -float(os.environ.get("SCHLEIFE_HOEHE", "0") or 0)
    if os.environ.get("SCHLEIFE_STAND") == "linie": return [(X, y, 0.0) for X in STAND]
    return [(d * np.sin(np.radians(w)), y, Z0 - d * np.cos(np.radians(w))) for w, d in BOGEN]


def _fotos(foto_p, pose_grad, seed0):
    """03.12. Runde 11: Foto je Standpunkt EINMAL (vorher je Teil und fuer ref/ein neu gerendert, bitgleich)."""
    return [S.foto_entzerrt(foto_p, S.Kamera(C=C, ziel=(0.0, 0.4, Z0)), seed=seed0 + i, pose_grad=pose_grad) for i, C in enumerate(_standorte())]


def _messen(foto_p, modell_p, teile, pose_grad, seed0, fotos=None):
    T = {t: {} for t in teile}
    for i, C in enumerate(_standorte()):
        kam = S.Kamera(C=C, ziel=(0.0, 0.4, Z0)); b = np.array([0.0, 0.4, Z0]) - kam.C; b /= np.linalg.norm(b)
        for t in teile:
            g = S.messen(foto_p, modell_p, kam, t, seed=seed0 + i, pose_grad=pose_grad, g=None if fotos is None else fotos[i])
            if g: g = dict(g, schaerfe=1.0)                    # alle gleich scharf -> Gute-Foto-Wahl nach Naehe (px_je_m), Gleichstand nach Reihenfolge STAND
            if g: T[t][f"f{i}"] = dict(praez=1.0, recall=1.0, mk_px=100, groesse=g, blick=[float(b[2]), float(b[0]), float(b[1])])
    return T


def synth_teile(einpflanz, welt_seed=0, pose_grad=0.1, tol_m=0.02):
    """-> (teile_ref, teile_ein, wahr, unveraendert) in der geeichten Welt. einpflanz {teil: d_m}."""
    M = fassade(); teile = sorted({p["teil"] for p in M})
    W = S.bautoleranz(M, tol_m, seed=welt_seed) if tol_m else M
    n_det = int(os.environ.get("SCHLEIFE_DETAIL", "0"))     # 03.12. Runde 8: unmodellierte Kleinform in der Wahrheit (Stueck-Falschmeldungen echt 7, synth 0)
    if n_det: W = S.unmodelliert(W, seed=welt_seed, n_je_teil=n_det)
    if os.environ.get("SCHLEIFE_MATERIAL"): W = S.einheitlich(W, streu=float(os.environ["SCHLEIFE_MATERIAL"]), seed=welt_seed)   # Runde 9: EIN Material
    F = S.mit_textur(W, textur=TEXTUR)
    E = M
    for t, d in einpflanz.items(): E = einpflanzen(E, t, d)
    fotos = _fotos(F, pose_grad, 100 * welt_seed)
    ref = _messen(F, M, teile, pose_grad, 100 * welt_seed, fotos); ein = _messen(F, E, teile, pose_grad, 100 * welt_seed, fotos)
    wahr = {t: (GROSS if d > 0 else KLEIN) for t, d in einpflanz.items()}
    return ref, ein, wahr, [t for t in teile if t not in einpflanz]


TEXTUR = dict(S.STEIN, fuge_dunkel=20.0)   # 03.12.: Fugen-Eichung (Streifenanteil echt V3 p50 0,23 / 42 % > 0,3; Fuge 35 -> 0,40 / 58 %, Fuge 20 -> 0,23 / 39 %)
SYNTH_FAELLE = [{"band": +0.10, "vorbau": -0.10}, {"uhr": +0.10, "aufsatz": -0.10}, {"kasten": -0.10, "pfeiler_l": +0.10}]


def _fall(a):
    """(einpflanz, welt_seed, kappung) -> synth_teile mit dieser Kappung (auch im Unterprozess)."""
    e, s, k = a; k0 = KS.KAPPUNG; KS.KAPPUNG = k
    try: return synth_teile(e, welt_seed=s)
    finally: KS.KAPPUNG = k0


def synth_punkte(seeds=None, kappungen=None):
    # 03.12.: SCHLEIFE_D=<m> = Einpflanzgroesse statt 0,10 (grob-Modus wie Pruefsatz: echte Nutzerbefunde sind grob, alle Varianten 10/11 ->
    # Synthetik mit 10 cm misst etwas anderes, Rangkorrelation 0,19)
    f = float(os.environ.get("SCHLEIFE_D", "0.10")) / 0.10
    # 03.12. Runde 11: SCHLEIFE_SEEDS=<n> Welten 0..n-1 (Standard 2 = 36 Kontrollzonen; echte Falschquote 1-3 % braucht >= 150 -> n 9 = 162)
    if seeds is None: seeds = tuple(range(int(os.environ.get("SCHLEIFE_SEEDS", "2"))))
    out = {}; npr = int(os.environ.get("SCHLEIFE_PROZESSE", "1") or 1)
    for k in (kappungen or os.environ.get("SCHLEIFE_KAPPUNG", "an").split(",")):
        auftraege = [({t: d * f for t, d in e.items()}, s, k) for s in seeds for e in SYNTH_FAELLE]
        if npr > 1:                                       # 03.12. Runde 11: Faelle parallel (SCHLEIFE_PROZESSE=n), Reihenfolge wie seriell
            from concurrent.futures import ProcessPoolExecutor
            with ProcessPoolExecutor(npr) as ex: daten = list(ex.map(_fall, auftraege))
        else:
            daten = [_fall(a) for a in auftraege]
        for v in VARIANTEN:
            tr = ne = fa = nk = 0
            with variante(v) as null:
                for ref, ein, wahr, unv in daten:
                    b = bewerten(urteile(ref, null), urteile(ein, null), wahr, unv); tr += b["treffer"]; ne += b["n_ein"]; fa += b["falsch"]; nk += b["n_kontrolle"]
            out[_mess_namen(k, v)] = dict(treffer=tr, n_ein=ne, falsch=fa, n_kontrolle=nk, punkte=round(tr / max(ne, 1) - fa / max(nk, 1), 4))
    return out


# ---- Realitaet ----
def _sha(p):
    return hashlib.sha1(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def echt_punkte(cfg):
    ref = json.load(open(cfg["ref"]))["teile"]; ein = json.load(open(cfg["ein"]))["teile"]
    W = json.load(open(cfg["wahrheit"]))["wahrheit"]
    # 03.12. Umriss-Besitzer (schleife_einpflanzen.umriss_anteil): Zone, deren eingepflanztes Teil seinen Aussenrand verliert, ist weder Treffer- noch Kontrollzone
    import schleife_einpflanzen as SE
    weg = [z for z, w in W.items() if (w.get("umriss") or {}).get("anteil", 1.0) < SE.UMRISS_MIN]
    if weg: print(f"  echt: Umriss-Besitzer gewechselt, nicht gewertet: {weg}")
    wahr = {z: w["erwartet"] for z, w in W.items() if z in ein and z not in weg}
    unv = [z for z in ein if z not in W and z.split("~")[0] not in weg and "~" not in z and z in ref
           and _sha(os.path.join(cfg["teile_ref"], z + ".stl")) == _sha(os.path.join(cfg["teile_ein"], z + ".stl")) is not None]
    out = {}
    for v in VARIANTEN:
        with variante(v) as null:
            out[_mess_namen(cfg.get("kappung", "an"), v)] = bewerten(urteile(ref, null), urteile(ein, null), wahr, unv)
    return out, unv


def spearman(a, b):
    from scipy.stats import spearmanr
    r = spearmanr(a, b); return None if r.correlation != r.correlation else round(float(r.correlation), 3)


def main(argv):
    aus = argv[argv.index("--aus") + 1] if "--aus" in argv else None
    echt = [argv[i + 1] for i, a in enumerate(argv) if a == "--echt"]
    sy = synth_punkte(); bericht = dict(synthetik=sy, echt={})
    print("VORHERSAGEKRAFT (Einpflanz-Test, Punkte = Trefferquote - Falschquote)")
    for v, d in sy.items(): print(f"  synth {v:22s}: Treffer {d['treffer']}/{d['n_ein']} Falsch {d['falsch']}/{d['n_kontrolle']} -> {d['punkte']}")
    E = {}
    for p in echt:
        cfg = json.load(open(p)); r, unv = echt_punkte(cfg); bericht["echt"][p] = dict(ergebnis=r, kontrollzonen=unv)
        print(f"  echt {os.path.basename(p)}: Kontrollzonen {unv}")
        for v, d in r.items():
            E.setdefault(v, []).append(d["punkte"])
            print(f"    {v:22s}: Treffer {d['treffer']}/{d['n_ein']} {d['treffer_zonen']} Falsch {d['falsch']}/{d['n_kontrolle']} {d['falsch_zonen']} nicht wertbar {d['nicht_wertbar']} -> {d['punkte']}")
    if E:
        vs = [v for v in sy if v in E]; a = [sy[v]["punkte"] for v in vs]; b = [float(np.mean(E[v])) for v in vs]   # nur in beiden Welten gemessene Varianten
        rho = spearman(a, b); bericht["rangkorrelation"] = rho
        print(f"RANGKORRELATION Synthetik/Realitaet ueber {len(vs)} Varianten: {rho} (Ziel >= 0,8)")
    if aus: json.dump(bericht, open(aus, "w"), indent=1, default=lambda o: sorted(o) if isinstance(o, set) else str(o))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
