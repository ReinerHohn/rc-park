#!/usr/bin/env python3
"""teil_beleg.py - TEIL-BELEG-PRUEFER: traegt jedes gebaute Vorsprung-Teil seine Fotokanten? (17.12.2026, Planschritt P2-P, MM93)

Anlass: Kurzkette kurz_20261217_102929, Pflichtbild Sued: ein weisser Balken (Verdachung f01 z 18,8-19,25, 0,18 m) und ein kleiner tiefer
(Verdachung f01 z 9,7, KET103-Phantom am Drachenbild kam zurueck) schweben auf der Wand. Weder Abweichungsfinder noch Bestenliste noch die
Bauteil-Tore meldeten sie: der Finder misst Modellkanten gegen Fotokanten mit TOL_M 0,2 m - eine Leiste, die 0,18 m vorsteht, deren Fotokante
aber eine gemalte/flache Linie an derselben Stelle ist, liegt im Toleranzband; die Bauteil-Tore pruefen, ob ein Teil eine Messzone hat, nicht ob
seine AUSLADUNG von den Fotos getragen wird. Hier wird genau das gefragt, je Teil und gepaart.

Verfahren (generisch, kein Name/Ort im Code; Gestalt nur aus Fotokanten - der Pruefer baut nichts, er belegt oder verwirft):
  1. Teile: jedes Element aus elemente.json (auch je Eintrag in 'masse'), das eine Fassade, eine Hoehe z0..z1 und eine Lage u (u0..u1 oder Liste u
     je Stueck) nennt und vorstehen soll (ausladung/auskragung > 0 oder typ *kopf*). Andere Bauteile: 'nicht_geprueft' mit Grund (gezaehlt).
  2. Gestalt aus dem GEBAUTEN STL (nicht aus elemente.json): Strahlen entlang -Fassadennormale ueber u x z -> Vorderflaeche w(u, z); Wandbezug je Spalte
     = Median ueber/unter dem Teil; Teilzellen = Vorsprung >= PROT_MIN_M. Daraus Stuecke (u-Laeufe), Profilknoten (Unterkante, groesste Ausladung,
     Oberkante) und die Modellkanten des Teils: waagerechte Linien je Profilknoten in der Vorderflaeche + senkrechte Stirnkanten.
     SCHWEBEND: Strahl durch das Teil trifft hinter seiner Rueckseite erst nach einer Luecke > SCHWEB_LUECKE_M die Wand (kein Wandanschluss).
  3. Je gutem Foto (gleicher Fotosatz wie der Abweichungsfinder des Laufs, --kameras_wie): Modellkanten 'vor' (wie gebaut) und 'flach' (gleiche Linie
     in der Wandebene = Teil ohne Ausladung) projizieren; nur Proben, die das Modell selbst nicht verdeckt (Strahl zur Probe) und frontal genug sehen.
     Beleg = Anteil der Proben mit richtungstreuer Fotokante <= TOL_PX; Zufall = gleiche Linien um +-ZUFALL_DZ_M verschoben (Kantendichte der Wand).
     Trennbar = die Fotos, in denen 'vor' und 'flach' >= TRENN_FAKTOR x TOL_PX auseinander liegen (nur sie sagen etwas ueber die Ausladung).
  4. Urteil je Teil (Phantom-Kandidat, wenn eins zutrifft):
     - 'keine_fotokante': Median ueber die sehenden Fotos von (Beleg - Zufall) < EXIST_MIN (Teil hat keine eigene Fotokante).
     - 'ausladung_ohne_beleg': bau_tor.urteil({foto: (flach, vor)}) auf den trennbaren Fotos sagt 'nicht bauen' (gepaart: das Teil mit Ausladung erklaert
       die Fotos nicht besser als dieselbe Linie flach) - Fotos uneinig oder flach besser -> OBERSTE REGEL: Teil nicht (so) bauen.
     - 'ungesehen': < MIN_FOTOS Fotos sehen das Teil.
     - 'schwebend': Anteil der Stichstrahlen mit Luecke hinter dem Teil >= SCHWEB_ANTEIL.
     Ausnahmen nur mit Beleg im Register (modelle/<obj>/teil_beleg_ausnahmen.json: {'<werkzeug>:<typ>:<fassade>:<z0>': 'Beleg ...'}).
Ausgabe: <aus>/teil_beleg.json (je Teil Kennzahlen + je Foto), Zeilen 'PHANTOM-KANDIDAT ...' (lauf-auswerten/Kurzkette greppen),
<aus>/teil_beleg_befunde.json im Befund-Format des Abweichungsfinders (art 'teil_ohne_beleg') fuer die Abweichungsliste, Bilder Foto|Modell je Kandidat.
Aufruf: tools/py tools/teil_beleg.py <objekt.json> --stl <stl> --elemente <ordner mit elemente.json> --aus <dir> [--kameras_wie abweichungen.json]
Grenzen: nur Vorsprung-Teile an Fassaden (Gesims/Band/Verdachung/Sohlbank/Kopf); Uhr, Galerie, Dach, Laterne, Fenster brauchen den Element-ID-Weg
(<stl>.schritte.npz, tools/element_ids.py) - dort fehlt bisher die Bauschritte-Datei in der Kurzkette. Kein SegFormer (Aeste/Kabel zaehlen als Kante:
das macht 'flach' und 'vor' gleich stark, nie eines allein besser)."""
import os, sys, re, json, math, argparse, time
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bau_tor

MINMM = 0.8                    # A Druckmindestmass H0 (Nutzerregel 20.11.: Mindestmass 0,8 mm)
PROT_MIN_M = 0.03              # B Vorsprung gilt ab 3 cm vor dem Wandbezug (halbes Druckmass; Quaderrelief der Kette liegt innerhalb +-0,07, Rillen 0,035)
TOL_PX = 2.0                   # B Fotokante traegt eine Probe bis 2 px je 1280 px Bildbreite (Kamerarauschen am Himmelsumriss 1,5 px, abweichungsfinder Rueckfall)
TRENN_FAKTOR = 1.0             # B 'vor' und 'flach' muessen >= 1 x Toleranz auseinander liegen, sonst sagt das Foto nichts ueber die Ausladung
GLEICH_TOL = 0.25              # B je Probe gilt eine Lage als naeher, wenn sie >= 0,25 x Toleranz naeher an der Fotokante liegt (sonst gleich)
BREITE_MESS = 2560             # B Arbeitsbreite (nie ueber Original): Ausladung 0,1-0,3 m sind bei 1280 px meist < 2 px (Messung 17.12.: 0 trennbare Fotos)
ZUFALL_DZ_M = (-0.6, -0.35, 0.35, 0.6)   # B Zufallslinien: dieselbe Linie um +-0,35/0,6 m verschoben (>= 2 Quaderlagen nicht, aber > Teilhoehe kleiner Leisten)
EXIST_MIN = 0.10               # B Beleg muss im Median >= 10 Prozentpunkte ueber der Kantendichte der Wand liegen (Zufall), sonst keine eigene Fotokante
KANTEN_OHNE_ANTEIL = 0.5       # B Teil ist Kandidat, wenn >= Haelfte seiner Teilkanten (nach Laenge) keine Fotokante haben (Mehrheit der Kanten erfunden)
MIN_SICHT = 0.5                # B Foto zaehlt fuer ein Teil, wenn >= 50 % seiner Proben im Bild, unverdeckt, frontal genug und fein genug sind
MIN_PROBEN = 12                # B ... und mindestens so viele Proben (1,2 m Linie bei 0,1 m Schritt)
MAX_MPP = 0.05                 # B Proben nur, wo 1 px <= 5 cm (Fernfotos: Ausladung unter dem Pixel)
MIN_COS = 0.15                 # B wie abweichungsfinder.sicht (cosv >= 0,15): streifender Blick zaehlt nicht
VIS_TOL_M = 0.08               # B Probe sichtbar, wenn der Sehstrahl hoechstens 8 cm vor ihr auf das Modell trifft (Kante selbst liegt auf zwei Flaechen)
SCHWEB_LUECKE_M = 0.01         # B Luecke zwischen Teilrueckseite und Wand > 1 cm = kein Wandanschluss (Netz verschweisst <= 7 mm, element_ids.EPS_M)
SCHWEB_ANTEIL = 0.5            # B Teil schwebt, wenn >= Haelfte der Stichstrahlen eine Luecke zeigen
U_SCHRITT_M = 0.05             # B Rasterweite der Gestaltabtastung
Z_SCHRITT_M = 0.02
PROBE_M = 0.10                 # B Probenabstand auf den Modellkanten
KOPF_FENSTER_M = 0.6           # B Suchfenster um ein Stueck mit Einzel-u (Kopf): +-0,6 m (Breiten der Koepfe 0,08..0,36 m)
W_AUSSEN_M = 4.0               # B Strahlstart vor der Fassade (Vorbauten < 1,5 m, element_ids.FASSADE_W_M)
BREITE = 1280                  # wie abweichungsfinder.BREITE
BILD_HALB_M = 1.0              # Sichtbild: Ausschnitt +-1 m um die Teilmitte (nur Darstellung)
# 17.12.2026 P2-P Teil 2 (MM94): AUSLADUNGS-SWEEP statt nur 'vor'/'flach' - Gesims f00/f03 k102929 galten als widerlegt, weil nur die GEBAUTE Ausladung gegen
# die Wandebene stand; echte Gesimse mit falscher Ausladung sind kein Phantom. Stufen = Vielfache der gebauten Ausladung (0 = Wandebene).
AUSLADUNG_STUFEN = (0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0)   # B Brueche der gebauten Ausladung; 2 x deckt 'zu flach gebaut' (Kette 0,15 statt V3 0,235)
SWEEP_TRENN = 2.0              # B eine Stufe zaehlt in einem Foto erst, wenn ihre Linie >= 2 x Toleranz von der Wandlinie liegt (sonst beruehren sich die
                               #   +-tol-Baender, die Kante des Wandanschlusses/der gemalten Linie traegt die Stufe mit; Attrappe test_teil_beleg C 'flach')
KORREKTUR_MIN = 0.25           # B Ausladung wird nur korrigiert, wenn die beste Stufe >= 25 % von der gebauten abweicht (eine Stufe des Sweeps)
# HOEHEN-SCAN: waagerechte Linien in der GEBAUTEN Vorderflaeche alle HOEHE_SCHRITT_M ueber die Teilhoehe; Fotokante je Linie ueber dem Median der Linien
# (Wanddichte) -> belegte Hoehe. Anlass: Gesims f01 z 26,85-28,06 (1,2 m), Foto: duennes Band, obere ~0,8 m ohne Fotokante, Teilkantenanteil nur 30 %.
HOEHE_SCHRITT_M = 0.05         # B halbe kleinste Teilhoehe (Abdeckplatte 0,07-0,10 m); feiner traegt die Toleranz (2 px ~ 5-10 cm) nicht
HOEHE_OHNE_MIN_M = 0.35        # B unbelegte Hoehe >= 0,35 m (wie ZUFALL_DZ_M: > eine Quaderlage, groesser als die Teilhoehe kleiner Leisten) = Befund
FASSADE_RE = re.compile(r"\b[fw](\d\d)\b")


def druck_min():
    return MINMM * float(os.environ.get("SCALE", "87")) / 1000.0


# ------------------------------------------------------------------ 1. Teile aus elemente.json (nur Lage, nie Gestalt)
def _zahl(*xs):
    for x in xs:
        if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(float(x)): return float(x)
    return None


def teile_aus_elementen(E):
    """-> (teile, nicht_geprueft). Teil: idx, sub, name, fassade ('f01'), z0, z1, fenster [(u_a, u_b)], ausladung_el, werkzeug, typ, n_fotos."""
    teile, nicht = [], []
    for i, e in enumerate(E or []):
        if not isinstance(e, dict): continue
        name = str(e.get("element", "")); gq = e.get("gestalt_quelle") if isinstance(e.get("gestalt_quelle"), dict) else {}
        m_ = FASSADE_RE.search(name); fid0 = e.get("fassade") or gq.get("fassade") or (("f" + m_.group(1)) if m_ else None)
        eintr = [x for x in e["masse"] if isinstance(x, dict)] if isinstance(e.get("masse"), list) else [e]
        typ = str(gq.get("typ") or e.get("typ") or "")
        for j, m in enumerate(eintr):
            fid = m.get("fassade") or fid0
            z0 = _zahl(m.get("z0"), e.get("z0") if m is not e else None, gq.get("z0")); z1 = _zahl(m.get("z1"), e.get("z1") if m is not e else None, gq.get("z1"))
            a_ = _zahl(m.get("ausladung"), m.get("auskragung"), m.get("vorsprung"))
            kopf = "kopf" in typ
            if not (a_ and a_ > 0) and not kopf:
                continue                                                         # kein Vorsprung-Teil (Wand, Relief, Fenster, Dach ...): nicht Aufgabe dieses Pruefers
            if fid is None or z0 is None or z1 is None or z1 <= z0:
                nicht.append(dict(idx=i, name=name[:90], grund="Vorsprung ohne Fassade/Hoehe z0..z1")); continue
            u0, u1 = _zahl(m.get("u0")), _zahl(m.get("u1"))
            if u0 is not None and u1 is not None and u1 > u0: fenster = [(u0, u1)]
            elif isinstance(m.get("u"), list) and m["u"]: fenster = [(float(u) - KOPF_FENSTER_M, float(u) + KOPF_FENSTER_M) for u in m["u"] if _zahl(u) is not None]
            elif _zahl(m.get("u")) is not None: fenster = [(float(m["u"]) - KOPF_FENSTER_M, float(m["u"]) + KOPF_FENSTER_M)]
            else:
                nicht.append(dict(idx=i, name=name[:90], grund="Vorsprung ohne Lage u")); continue
            teile.append(dict(idx=i, sub=j, name=name[:120] + (f" [{j}]" if len(eintr) > 1 else ""), fassade=str(fid), z0=z0, z1=z1, fenster=fenster,
                              ausladung_el=a_, werkzeug=gq.get("werkzeug"), typ=typ or None, n_fotos_quelle=gq.get("n_fotos", m.get("fotos"))))
    return teile, nicht


def ausnahmen_laden(pfad):
    try: d = json.load(open(pfad))
    except Exception: return {}
    return {str(k): str(v) for k, v in d.items() if isinstance(v, str) and v.strip()} if isinstance(d, dict) else {}


def ausnahme_schluessel(t):
    return f"{t.get('werkzeug')}:{t.get('typ')}:{t['fassade']}:{t['z0']:.2f}"


# ------------------------------------------------------------------ 2. Gestalt aus dem STL
def fassaden_rahmen(fas, fid):
    for f in fas:
        if str(f.get("id")) == fid:
            n = np.r_[np.asarray(f["n"][:2], float), 0.0]; d = np.r_[np.asarray(f["d"][:2], float), 0.0]; o = np.r_[np.asarray(f["o"][:2], float), 0.0]
            return n / np.linalg.norm(n), d / np.linalg.norm(d), o
    return None


def _erster(ray, O, D):
    """Erster Treffer je Strahl -> Abstand (nan ohne Treffer)."""
    out = np.full(len(O), np.nan)
    if not len(O): return out
    loc, ir, _ = ray.intersects_location(O, D, multiple_hits=False)
    if len(ir): out[ir] = np.linalg.norm(loc - O[ir], axis=1)
    return out


def teil_gestalt(ray, rahmen, t, dmin):
    """Vorderflaeche des gebauten Teils im STL -> Stuecke [dict(u_a, u_b, z_lo, z_hi, w_wand, knoten [(z, a)], a_max)] oder [] (nicht im STL)."""
    n, d, o = rahmen; ez = np.array([0.0, 0.0, 1.0]); stuecke = []
    rand = max(0.3, 0.5 * (t["z1"] - t["z0"]))
    for (ua, ub) in t["fenster"]:
        us = np.arange(ua - 0.2, ub + 0.2 + 1e-9, U_SCHRITT_M); zs = np.arange(t["z0"] - rand, t["z1"] + rand + 1e-9, Z_SCHRITT_M)
        U, Z = np.meshgrid(us, zs, indexing="ij")
        O = o + U.reshape(-1, 1) * d + Z.reshape(-1, 1) * ez + W_AUSSEN_M * n
        s = _erster(ray, O, np.broadcast_to(-n, O.shape).copy()); w = (W_AUSSEN_M - s).reshape(U.shape)
        innen = (Z >= t["z0"] - 0.1) & (Z <= t["z1"] + 0.1)
        bez = np.where(~innen & np.isfinite(w), w, np.nan)
        with np.errstate(all="ignore"): wand = np.nanmedian(bez, axis=1)
        prot = w - wand[:, None]
        teil = innen & np.isfinite(prot) & (prot >= PROT_MIN_M)
        sp = teil.any(1) & np.isfinite(wand)
        # u-Laeufe (Luecke <= 2 Rasterschritte)
        idx = np.nonzero(sp)[0]
        if not len(idx): continue
        laeufe = []; a0 = idx[0]; p = idx[0]
        for k in idx[1:]:
            if k - p > 2: laeufe.append((a0, p)); a0 = k
            p = k
        laeufe.append((a0, p))
        for (a0, a1) in laeufe:
            if (a1 - a0 + 1) * U_SCHRITT_M < 2 * U_SCHRITT_M: continue
            sel = slice(a0, a1 + 1); tz = teil[sel].any(0)
            if not tz.any(): continue
            with np.errstate(all="ignore"): prof = np.nanmedian(np.where(teil[sel], prot[sel], np.nan), axis=0)
            zi = np.nonzero(tz)[0]; z_lo, z_hi = float(zs[zi[0]]), float(zs[zi[-1]])
            k_max = int(np.nanargmax(np.where(tz, prof, -np.inf))); a_max = float(prof[k_max])
            kn = sorted({(round(z_lo, 3), float(prof[zi[0]])), (round(float(zs[k_max]), 3), a_max), (round(z_hi, 3), float(prof[zi[-1]]))})
            pz = [(round(float(zs[k]), 3), round(float(prof[k]), 3)) for k in range(zi[0], zi[-1] + 1) if tz[k] and np.isfinite(prof[k])]
            stuecke.append(dict(u_a=float(us[a0]), u_b=float(us[a1]), z_lo=z_lo, z_hi=z_hi, w_wand=float(np.nanmedian(wand[sel])), knoten=kn,
                                a_max=round(a_max, 3), sichtbar_im_stl=a_max >= dmin, profil_z=pz))
    return stuecke


def schwebend(ray, rahmen, st):
    """Stichstrahlen durch das Stueck (Mitte der groessten Ausladung): Anteil mit Luecke Rueckseite -> Wand > SCHWEB_LUECKE_M."""
    n, d, o = rahmen; ez = np.array([0.0, 0.0, 1.0])
    us = np.linspace(st["u_a"], st["u_b"], 7)[1:-1]; z = max(st["knoten"], key=lambda k: k[1])[0]
    zs = [z, 0.5 * (st["z_lo"] + st["z_hi"])]; n_l = n_g = 0
    for u in us:
        for zz in zs:
            O = (o + u * d + zz * ez + W_AUSSEN_M * n)[None]; loc, ir, _ = ray.intersects_location(O, (-n)[None], multiple_hits=True)
            if not len(loc): continue
            w = np.sort(((loc - o) @ n))[::-1]                                    # vorne -> hinten
            w = w[np.concatenate([[True], np.diff(w) < -1e-4])]
            if w[0] < st["w_wand"] + PROT_MIN_M: continue                         # Strahl trifft das Teil hier nicht
            n_g += 1
            if len(w) >= 3 and w[1] > st["w_wand"] + SCHWEB_LUECKE_M and w[1] - w[2] > SCHWEB_LUECKE_M: n_l += 1
    return (n_l / n_g if n_g else 0.0), n_g


def modellkanten_proben(rahmen, st):
    """Proben (N,3) 'vor' und 'flach', Richtung je Probe (N,3) und Linienkennung - waagerechte Linien je Profilknoten mit Ausladung + Stirnkanten."""
    n, d, o = rahmen; ez = np.array([0.0, 0.0, 1.0]); dmin = druck_min()
    V, F_, R_, L = [], [], [], []
    us = np.arange(st["u_a"], st["u_b"] + 1e-9, PROBE_M)
    if len(us) < 2: us = np.array([st["u_a"], st["u_b"]])
    for li, (z, a) in enumerate(st["knoten"]):
        if a < 0.5 * dmin: continue                                               # Knoten in der Wand: vor == flach, sagt nichts
        for u in us:
            V.append(o + u * d + z * ez + (st["w_wand"] + a) * n); F_.append(o + u * d + z * ez + st["w_wand"] * n); R_.append(d); L.append(li)
    a_st = max(a for _, a in st["knoten"]); zz = np.arange(st["z_lo"], st["z_hi"] + 1e-9, min(PROBE_M, max(0.02, (st["z_hi"] - st["z_lo"]) / 4)))
    for li, u in ((100, st["u_a"]), (101, st["u_b"])):
        for z in zz:
            V.append(o + u * d + z * ez + (st["w_wand"] + a_st) * n); F_.append(o + u * d + z * ez + st["w_wand"] * n); R_.append(ez); L.append(li)
    return np.asarray(V, float).reshape(-1, 3), np.asarray(F_, float).reshape(-1, 3), np.asarray(R_, float).reshape(-1, 3), np.asarray(L, int)


def hoehen_proben(rahmen, st):
    """HOEHEN-SCAN: waagerechte Linien in der gebauten Vorderflaeche (w_wand + a(z)) alle HOEHE_SCHRITT_M von z_lo bis z_hi -> (S (N,6) = Vorderpunkt + derselbe
    Punkt in der Wandebene, Lz (N,) Index, zs)."""
    n, d, o = rahmen; ez = np.array([0.0, 0.0, 1.0])
    pz = st.get("profil_z") or [(z, a) for z, a in st["knoten"]]
    zp = np.array([z for z, _ in pz], float); ap = np.maximum(np.array([a for _, a in pz], float), 0.0)
    zs = np.arange(st["z_lo"], st["z_hi"] + 1e-9, HOEHE_SCHRITT_M)
    if len(zs) < 2: return np.zeros((0, 6)), np.zeros(0, int), zs
    us = np.arange(st["u_a"], st["u_b"] + 1e-9, PROBE_M)
    if len(us) < 2: us = np.array([st["u_a"], st["u_b"]])
    S, Lz = [], []
    for k, z in enumerate(zs):
        a = float(np.interp(z, zp, ap)) if len(zp) else 0.0
        for u in us: S.append(np.r_[o + u * d + z * ez + (st["w_wand"] + a) * n, o + u * d + z * ez + st["w_wand"] * n]); Lz.append(k)
    return np.asarray(S, float).reshape(-1, 6), np.asarray(Lz, int), zs


# ------------------------------------------------------------------ 3. Fotos
def kamera_projektion(cam, P0, rv):
    R = np.asarray(cam["R"], float); t = np.asarray(cam["k"]["t"], float)
    def proj(X):
        Xc = (np.asarray(X, float) + rv) @ R.T + t
        z = Xc[:, 2]; zz = np.where(z > 1e-6, z, np.nan)
        return np.stack([P0["f"] * Xc[:, 0] / zz + P0["cx"], P0["f"] * Xc[:, 1] / zz + P0["cy"]], 1), z
    C = -R.T @ t - rv                                                            # Kamerazentrum im STL-Rahmen
    return proj, C


BILD_KLASSEN = ("painting", "poster", "bulletin board", "trade name")   # flache Bilder sind keine Verdecker: ihre Kanten pruefen gerade 'vor' gegen 'flach'


def stoer_maske(AF, seg_dir, segnamen, nr, H, W):
    """Verdecker (Baum, Auto, Mast ... = abweichungsfinder.STOER ohne flache Bilder) aus der SegFormer-Karte des Finders (gleiche Entzerrung), auf H x W.
    None, wenn keine Karte da ist (wird gezaehlt)."""
    if not seg_dir: return None
    seg = None
    for d_ in ([seg_dir] if isinstance(seg_dir, str) else seg_dir):
        p_ = os.path.join(d_, nr + ".png")
        if os.path.exists(p_): seg = cv2.imread(p_, cv2.IMREAD_GRAYSCALE); break
    if seg is None: return None
    if seg.shape != (H, W): seg = cv2.resize(seg, (W, H), interpolation=cv2.INTER_NEAREST)
    sid = [k for k, v in segnamen.items() if v in AF.STOER and v not in BILD_KLASSEN]
    k = max(3, int(round(7 * max(H, W) / float(BREITE))) | 1)
    return cv2.dilate(np.isin(seg, sid).astype(np.uint8), np.ones((k, k), np.uint8)).astype(bool)


def foto_kanten(AF, cam, breite, seg_dir=None, segnamen=None):
    """Foto in Arbeitsgroesse min(breite, Original) - nie hochskaliert; tol = TOL_PX je BREITE-Pixel auf die Arbeitsgroesse umgerechnet
    (Kamerarauschen waechst mit der Aufloesung, Ausladungen von 0,1 m sind bei 1280 px oft < 2 px). Verdecker-Pixel (SegFormer) zaehlen nicht:
    Messung 17.12. ohne Maske - die trennschaerfsten Fotos der Verdachung f01 z 19 sahen nur Linden-/Astkanten."""
    W0, H0 = float(cam["k"]["bild"][0]), float(cam["k"]["bild"][1])
    b = int(min(breite, max(W0, H0)))
    im, P0 = AF.foto_arbeit(cam, b)
    if im is None: return None
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    rand = cv2.dilate((gray == 0).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool)
    st = stoer_maske(AF, seg_dir, segnamen or {}, cam["nr"], P0["H"], P0["W"])
    if st is not None: rand = rand | st
    fe = (AF.otsu_canny(gray) | AF.chroma_canny(im)) & ~rand
    dts, _ = AF.richtungs_dt(fe, AF.richtung(fe))
    return dict(im=im, P0=P0, dts=dts, rand=rand, tol=TOL_PX * max(P0["W"], P0["H"]) / float(BREITE), seg=st is not None)


def _bins(px_a, px_b):
    """Richtungsklasse (Gradient = Linie + 90 Grad, 8 Klassen) aus zwei Bildpunkten je Probe."""
    ang = (np.degrees(np.arctan2(px_b[:, 1] - px_a[:, 1], px_b[:, 0] - px_a[:, 0])) + 90.0) % 180.0
    return (ang // 22.5).astype(np.int32) % 8


def _dt(dts, px, bins, H, W):
    x = np.clip(np.round(px[:, 0]).astype(int), 0, W - 1); y = np.clip(np.round(px[:, 1]).astype(int), 0, H - 1)
    d = np.full(len(px), 1e6, np.float32)
    for i, dt in enumerate(dts):
        s = bins == i
        if s.any(): d[s] = dt[y[s], x[s]]
    return d


def _sicht(ray, fk, proj, C, n, V, F_):
    """Proben, die im Bild liegen (beide Lagen), nicht im Verdecker/Rand, frontal und fein genug sind und die das Modell selbst nicht verdeckt."""
    P0 = fk["P0"]; H, W = P0["H"], P0["W"]
    pv, zv = proj(V); pf, _ = proj(F_)
    rb = max(4, int(0.012 * max(W, H)))
    ok = np.isfinite(pv).all(1) & np.isfinite(pf).all(1) & (zv > 1)
    ok &= (pv[:, 0] >= rb) & (pv[:, 0] < W - rb) & (pv[:, 1] >= rb) & (pv[:, 1] < H - rb) & (pf[:, 0] >= rb) & (pf[:, 0] < W - rb) & (pf[:, 1] >= rb) & (pf[:, 1] < H - rb)
    if ok.any():
        for p_ in (pv, pf):
            xi = np.clip(np.nan_to_num(p_[:, 0]).astype(int), 0, W - 1); yi = np.clip(np.nan_to_num(p_[:, 1]).astype(int), 0, H - 1); ok &= ~fk["rand"][yi, xi]
    s = V - C; dist = np.linalg.norm(s, axis=1); D = s / dist[:, None]
    ok &= (-(D @ n) >= MIN_COS) & (zv / P0["f"] * max(W, H) / float(BREITE) <= MAX_MPP)     # MAX_MPP je 1280-px-Pixel (wie der Finder)
    if ok.sum() >= MIN_PROBEN:
        idx = np.nonzero(ok)[0]; hit = _erster(ray, np.broadcast_to(C, (len(idx), 3)).copy(), D[idx])
        ok[idx] &= ~(np.isfinite(hit) & (hit < dist[idx] - VIS_TOL_M))
    return ok, pv, pf


def hoehe_im_foto(ray, fk, proj, C, n, S, Lz):
    """HOEHEN-SCAN in EINEM Foto: je Scanlinie Beleg (Anteil Proben mit waagerechter Fotokante <= tol) minus Zufall (dieselbe Linie um ZUFALL_DZ_M
    verschoben, wie die Teilkanten) -> {k: beleg - zufall} (nur Linien mit >= 3 sichtbaren Proben)."""
    if S is None or not len(S): return None
    S, Sw = S[:, :3], S[:, 3:]                                                     # Vorderflaeche + dieselbe Linie in der Wandebene (Anschluss/Schatten)
    ok, ps, pw = _sicht(ray, fk, proj, C, n, S, Sw)
    if ok.sum() < MIN_PROBEN: return None
    P0 = fk["P0"]; H, W = P0["H"], P0["W"]; tol = float(fk.get("tol", TOL_PX))
    quer = np.cross([0, 0, 1.0], n); quer /= max(np.linalg.norm(quer), 1e-9)
    Sk, Swk, Lk, ps, pw = S[ok], Sw[ok], np.asarray(Lz)[ok], ps[ok], pw[ok]
    b = _bins(ps, proj(Sk + 0.1 * quer)[0])
    # nur die Vorderflaeche: mit 'ODER Wandanschluss' traegt die Quadertextur der Wand jede Hoehe (Messung 17.12. k102929: Gesims f03 echt -> rot)
    hit = (_dt(fk["dts"], ps, b, H, W) <= tol).astype(float)
    zs_ = np.zeros(len(Sk)); zn = np.zeros(len(Sk)); ez = np.array([0, 0, 1.0])
    for dz in ZUFALL_DZ_M:
        pz, _ = proj(Sk + dz * ez); okz = np.isfinite(pz).all(1) & (pz[:, 0] >= 0) & (pz[:, 0] < W) & (pz[:, 1] >= 0) & (pz[:, 1] < H)
        if okz.any(): zs_[okz] += _dt(fk["dts"], pz[okz], b[okz], H, W) <= tol; zn[okz] += 1
    zq = np.where(zn > 0, zs_ / np.maximum(zn, 1), np.nan); out = {}
    for k in np.unique(Lk):
        s_ = Lk == k
        if s_.sum() >= 3 and np.isfinite(zq[s_]).any(): out[int(k)] = round(float(hit[s_].mean() - np.nanmean(zq[s_])), 3)
    return out or None


def foto_messen_teil(ray, fk, proj, C, n, V, F_, R_, L=None, S=None, Lz=None):
    """Beleg 'vor', 'flach', Zufall, Trennung (px), Sichtanteil, Ausladungs-Sweep und Hoehen-Scan eines Stuecks in EINEM Foto."""
    P0 = fk["P0"]; H, W = P0["H"], P0["W"]
    ok, pv, pf = _sicht(ray, fk, proj, C, n, V, F_)
    r = dict(n=int(len(V)), n_ok=int(ok.sum()), sicht=round(float(ok.mean()) if len(V) else 0.0, 3))
    if ok.sum() < MIN_PROBEN or r["sicht"] < MIN_SICHT: return r
    L = np.zeros(len(V), int) if L is None else np.asarray(L)[ok]
    V, F_, R_, pv, pf = V[ok], F_[ok], R_[ok], pv[ok], pf[ok]
    b = _bins(pv, proj(V + 0.1 * R_)[0])
    dv = _dt(fk["dts"], pv, b, H, W); df = _dt(fk["dts"], pf, b, H, W)
    tol = float(fk.get("tol", TOL_PX)); zuf = []; zs = np.zeros(len(V)); zn = np.zeros(len(V))
    quer = np.cross(n, [0, 0, 1.0])                                               # waagerecht in der Wand (Verschiebung senkrechter Linien)
    for dz in ZUFALL_DZ_M:
        sh = np.where(np.abs(R_[:, 2:3]) > 0.5, dz * quer, dz * np.array([0, 0, 1.0]))
        pz, _ = proj(V + sh); okz = np.isfinite(pz).all(1) & (pz[:, 0] >= 0) & (pz[:, 0] < W) & (pz[:, 1] >= 0) & (pz[:, 1] < H)
        if okz.sum() >= MIN_PROBEN:
            hz = _dt(fk["dts"], pz[okz], b[okz], H, W) <= tol; zuf.append(float(hz.mean())); zs[okz] += hz; zn[okz] += 1
    # JE TEILKANTE (Profilknoten-Linie / Stirnkante): Beleg (vor oder flach traegt) minus Zufall derselben Linie
    treff = (np.minimum(dv, df) <= tol).astype(float); zq = np.where(zn > 0, zs / np.maximum(zn, 1), np.nan)
    linien = {}
    for l_ in np.unique(L):
        s_ = L == l_
        if s_.sum() >= 3 and np.isfinite(zq[s_]).any(): linien[str(int(l_))] = [round(float(treff[s_].mean() - np.nanmean(zq[s_])), 3), int(s_.sum())]
    # Trennung senkrecht zur Bildlinie (in Einheiten der Toleranz)
    lv = proj(V + 0.1 * R_)[0] - pv; lv /= np.maximum(np.linalg.norm(lv, axis=1, keepdims=True), 1e-9)
    dd = pf - pv; perp = np.abs(dd[:, 0] * lv[:, 1] - dd[:, 1] * lv[:, 0])
    # GEPAART je Probe: welche Lage liegt naeher an der Fotokante (nur Proben mit einer Kante in Reichweite, Unterschied >= GLEICH_TOL x tol)
    nah = np.minimum(dv, df) <= tol; nv = int(nah.sum())
    pv_ = float(((df - dv >= GLEICH_TOL * tol) & nah).sum() / nv) if nv else 0.0; pf_ = float(((dv - df >= GLEICH_TOL * tol) & nah).sum() / nv) if nv else 0.0
    # AUSLADUNGS-SWEEP (MM94): dieselben Proben in Stufen zwischen Wandebene und 2 x gebaut; je Stufe Anteil mit Fotokante <= tol
    # je Stufe Anteil der Proben mit Fotokante <= tol (dieselben Proben, Lage zwischen Wandebene und 2 x gebaut)
    # Zufall JE STUFE (dieselbe Stufe um ZUFALL_DZ_M verschoben): weit vorgezogene Lagen liegen im Bild ueber anderer Wand (Messung 17.12. Kopf f01 z 8,8:
    # Stufe 2 x 'belegt' nur gegen den Zufall der gebauten Lage)
    # Je Probe und Stufe zaehlt nur, wer im Bild >= SWEEP_TRENN x tol von JEDER Wandlinie des Teils liegt (Anschluss/gemalte Linie aller Profilknoten
    # und Stirnkanten): sonst traegt deren Kante die Vorderlage mit (Attrappe C 'flach': Stufe 1 x landete auf der gemalten Nachbarlinie).
    wl = np.zeros((H, W), np.uint8)
    for l_ in np.unique(L):
        q_ = np.round(pf[L == l_]).astype(np.int32)
        if len(q_) >= 2: cv2.polylines(wl, [q_.reshape(-1, 1, 2)], False, 1, 1)
        elif len(q_): cv2.circle(wl, tuple(int(x) for x in q_[0]), 0, 1, -1)
    wdt = cv2.distanceTransform((wl == 0).astype(np.uint8), cv2.DIST_L2, 3)
    sweep, sweep_z = [], []
    for f in AUSLADUNG_STUFEN:
        Pf = F_ + f * (V - F_); pp = proj(Pf)[0]
        xi = np.clip(np.nan_to_num(pp[:, 0]).astype(int), 0, W - 1); yi = np.clip(np.nan_to_num(pp[:, 1]).astype(int), 0, H - 1)
        frei = wdt[yi, xi] >= SWEEP_TRENN * tol
        if f == 0 or frei.sum() < MIN_PROBEN: sweep.append(None); sweep_z.append(None); continue
        sweep.append(round(float((_dt(fk["dts"], pp[frei], b[frei], H, W) <= tol).mean()), 3)); zz = []
        for dz in ZUFALL_DZ_M:
            sh = np.where(np.abs(R_[:, 2:3]) > 0.5, dz * quer, dz * np.array([0, 0, 1.0])); pz, _ = proj(Pf[frei] + sh[frei])
            okz = np.isfinite(pz).all(1) & (pz[:, 0] >= 0) & (pz[:, 0] < W) & (pz[:, 1] >= 0) & (pz[:, 1] < H)
            if okz.sum() >= MIN_PROBEN: zz.append(float((_dt(fk["dts"], pz[okz], b[frei][okz], H, W) <= tol).mean()))
        sweep_z.append(round(float(np.mean(zz)), 3) if zz else None)
    hs = hoehe_im_foto(ray, fk, proj, C, n, S, Lz)
    if hs: r["hoehe"] = hs
    r.update(sweep=sweep, sweep_zufall=sweep_z, vor=round(float((dv <= tol).mean()), 3), flach=round(float((df <= tol).mean()), 3),
             zufall=round(float(np.mean(zuf)), 3) if zuf else None, trennung_px=round(float(np.median(perp)), 2), tol_px=round(tol, 2),
             trennung_tol=round(float(np.median(perp)) / tol, 2), paar_vor=round(pv_, 3), paar_flach=round(pf_, 3), paar_n=nv, linien=linien,
             mpp=round(float(np.median(proj(V)[1]) / P0["f"]), 4))
    return r


# ------------------------------------------------------------------ 4. Urteil
def widerlegt(bt):
    """Spiegel von bau_tor.urteil: 'flach' gepaart besser - Mittel <= -DELTA_MIN, schlechter > VERHAELTNIS x besser, >= MIN_FOTOS Fotos flach besser."""
    return (bt["delta_mittel"] <= -bau_tor.DELTA_MIN and bt["n_schlechter"] > bau_tor.VERHAELTNIS * bt["n_besser"]
            and bt["n_schlechter"] >= bau_tor.MIN_FOTOS)


def sweep_urteil(sehen, a_max):
    """AUSLADUNGS-SWEEP (MM94). Eine echte Leiste zeigt im Foto ZWEI Kanten: Vorderkante (Lage a) und Anschluss an die Wand (Lage 0, Schatten/Untersicht);
    eine gemalte Linie nur die in der Wandebene. Darum wird nicht 'vor gegen flach' verglichen (beide koennen tragen), sondern je Stufe f > 0, ob an der
    Vorderlage eine EIGENE Fotokante ueber dem Zufall der Wand liegt - nur mit Proben, die im Bild >= SWEEP_TRENN x tol von allen Wandlinien des Teils liegen.
    Gepaart je Foto (bau_tor.urteil): Modell OHNE Vorsprung erwartet dort nur Zufall, MIT Vorsprung eine Kante -> (zufall, beleg_f).
    -> dict(stufen_m, beleg_ueber_zufall, n_fotos je Stufe, beste_m, gegen_zufall (bau_tor), korrektur_m) oder None."""
    sw = {k: v for k, v in sehen.items() if isinstance(v.get("sweep"), list) and len(v["sweep"]) == len(AUSLADUNG_STUFEN) and v.get("zufall") is not None}
    if not sw: return None
    tr = lambda v: v.get("trennung_tol", v.get("trennung_px", 0) / TOL_PX)
    med, nf, urt = [], [], []
    for i, f in enumerate(AUSLADUNG_STUFEN):
        zf = lambda v: (v.get("sweep_zufall") or [None] * len(AUSLADUNG_STUFEN))[i]
        g = {k: (zf(v) if zf(v) is not None else v["zufall"], v["sweep"][i]) for k, v in sw.items() if f > 0 and v["sweep"][i] is not None}
        nf.append(len(g)); med.append(round(float(np.median([b_ - z_ for z_, b_ in g.values()])), 3) if len(g) >= bau_tor.MIN_FOTOS else None)
        urt.append(bau_tor.urteil(g) if len(g) >= bau_tor.MIN_FOTOS else None)
    ok = [i for i, m in enumerate(med) if m is not None]
    kurz = lambda u: None if u is None else {k: u[k] for k in ("bauen", "n", "n_besser", "n_schlechter", "delta_mittel", "grund")}
    r = dict(stufen_m=[round(f * a_max, 3) for f in AUSLADUNG_STUFEN], beleg_ueber_zufall=med, n_fotos=nf, beste_m=None, gegen_zufall=None, korrektur_m=None)
    if not ok: return r
    ib = max(ok, key=lambda i: (med[i], -abs(AUSLADUNG_STUFEN[i] - 1.0)))       # Gleichstand -> naeher an der gebauten
    i1 = AUSLADUNG_STUFEN.index(1.0)
    r.update(beste_m=round(AUSLADUNG_STUFEN[ib] * a_max, 3), gegen_zufall=kurz(urt[ib]), gebaut=kurz(urt[i1]))
    if (urt[ib]["bauen"] and abs(AUSLADUNG_STUFEN[ib] - 1.0) >= KORREKTUR_MIN
            and (med[i1] is None or med[ib] - med[i1] >= bau_tor.DELTA_MIN)): r["korrektur_m"] = r["beste_m"]
    return r


def hoehe_urteil(sehen, zs, z_lo, z_hi, knoten_beleg=None):
    """HOEHE eines Teils aus Fotokanten. Grundlage: die waagerechten UMRISS-Teilkanten (Profilknoten, je Beleg - Zufall ueber >= MIN_FOTOS Fotos);
    traegt die oberste/unterste Umrisskante keine Fotokante (< EXIST_MIN), endet die belegte Hoehe an der naechsten belegten Knotenlinie. Der HOEHEN-SCAN
    (Linien alle HOEHE_SCHRITT_M in der Vorderflaeche, Median Beleg - Zufall) verfeinert die Grenze nach aussen bis zur aeussersten Scanlinie mit Fotokante.
    knoten_beleg [(z, beleg_ueber_zufall)] nur gemessene Knoten. -> dict(fotokanten_z, profil, belegt_z, ohne_oben_m, ohne_unten_m, grenze) oder None."""
    ex = {}
    for v in sehen.values():
        for k, x in (v.get("hoehe") or {}).items(): ex.setdefault(int(k), []).append(float(x))
    lin = {k: float(np.median(x)) for k, x in ex.items() if len(x) >= bau_tor.MIN_FOTOS and zs is not None and 0 <= int(k) < len(zs)}
    fk = sorted(round(float(zs[k]), 3) for k, m in lin.items() if m >= EXIST_MIN)
    r = dict(fotokanten_z=fk, profil={str(round(float(zs[k]), 2)): round(m, 3) for k, m in sorted(lin.items())})
    kb = sorted((float(z), float(m)) for z, m in (knoten_beleg or []))
    if len(kb) < 2: return r
    bel = [z for z, m in kb if m >= EXIST_MIN]
    if not bel: return r                                                          # gar keine Umrisskante belegt -> keine_fotokante ist zustaendig
    oben, unten = max(bel), min(bel)
    if kb[-1][1] < EXIST_MIN:                                                     # oberste Umrisskante ohne Beleg: Scan darf die Grenze bis zur letzten Kante heben
        oben = max([oben] + [z for z in fk if z < kb[-1][0]])
    if kb[0][1] < EXIST_MIN:
        unten = min([unten] + [z for z in fk if z > kb[0][0]])
    r.update(belegt_z=[round(unten, 3), round(oben, 3)], ohne_oben_m=round(max(0.0, kb[-1][0] - oben), 3) if kb[-1][1] < EXIST_MIN else 0.0,
             ohne_unten_m=round(max(0.0, unten - kb[0][0]), 3) if kb[0][1] < EXIST_MIN else 0.0,
             grenze="Umrisskanten (Profilknoten) + Hoehen-Scan der Vorderflaeche")
    return r


def urteil_teil(je_foto, schweb_anteil, a_max, dmin, ausnahme=None, linien_name=None, hoehe_zs=None, z_lo=None, z_hi=None):
    """je_foto {nr: foto_messen_teil-Ergebnis} -> dict(kandidat, gruende, ...). Reine Funktion (Test ohne GPU/Fotos)."""
    sehen = {k: v for k, v in je_foto.items() if "vor" in v}
    trenn = {k: v for k, v in sehen.items() if v.get("trennung_tol", v.get("trennung_px", 0) / TOL_PX) >= TRENN_FAKTOR}
    sw = sweep_urteil(sehen, a_max)
    ex = [max(v["vor"], v["flach"]) - (v["zufall"] if v.get("zufall") is not None else 0.0) for v in sehen.values()]
    exist = float(np.median(ex)) if ex else None
    bt = bau_tor.urteil({k: (v.get("paar_flach", v["flach"]), v.get("paar_vor", v["vor"])) for k, v in trenn.items()})
    gr = []; info = []
    # je Teilkante: Median ueber die Fotos (>= MIN_FOTOS) von Beleg - Zufall; Gewicht = Probenzahl (Laenge)
    lw = {}
    for v in sehen.values():
        for l_, (e_, n_) in (v.get("linien") or {}).items(): lw.setdefault(l_, []).append((e_, n_))
    kanten = {l_: (float(np.median([e for e, _ in x])), float(np.median([n for _, n in x])), len(x)) for l_, x in lw.items() if len(x) >= bau_tor.MIN_FOTOS}
    ohne = [l_ for l_, (m_, _, _) in kanten.items() if m_ < EXIST_MIN]
    kz = {l_: float(str(nm_).split("z ")[1].split(" ")[0]) for l_, nm_ in (linien_name or {}).items() if str(nm_).startswith("Kante z ")}
    hu = hoehe_urteil(sehen, hoehe_zs, z_lo, z_hi, [(kz[l_], kanten[l_][0]) for l_ in kanten if l_ in kz]) if z_lo is not None else None
    gew = sum(n_ for _, n_, _ in kanten.values()); anteil_ohne = (sum(kanten[l_][1] for l_ in ohne) / gew) if gew else None
    nm = linien_name or {}
    if len(sehen) < bau_tor.MIN_FOTOS: gr.append(f"ungesehen: nur {len(sehen)} Fotos sehen das Teil (verlangt {bau_tor.MIN_FOTOS})")
    elif anteil_ohne is not None and anteil_ohne >= KANTEN_OHNE_ANTEIL:
        gr.append(f"keine_fotokante: {len(ohne)} von {len(kanten)} Teilkanten ({anteil_ohne:.0%} der Laenge) ohne Fotobeleg ueber Zufall "
                  f"(< {EXIST_MIN}): " + ", ".join(f"{nm.get(l_, l_)} {kanten[l_][0]:+.2f}" for l_ in sorted(ohne, key=lambda x: kanten[x][0])))
    elif ohne:
        info.append("teilkanten_ohne_beleg: " + ", ".join(f"{nm.get(l_, l_)} {kanten[l_][0]:+.2f}" for l_ in ohne))
    if a_max >= dmin and len(sehen) >= bau_tor.MIN_FOTOS:
        if sw and sw.get("gegen_zufall") and sw["gegen_zufall"]["bauen"]:
            # SWEEP: an einer Vorderlage > 0 liegt eine eigene Fotokante ueber dem Zufall (gepaart) -> echtes Teil, auch wenn 'flach' die Kante ebenfalls traegt
            gz = sw["gegen_zufall"]
            info.append(f"ausladung_sweep: Vorderkante bei {sw['beste_m']:.3f} m (gebaut {a_max:.3f}), ueber Zufall besser {gz['n_besser']}/schlechter {gz['n_schlechter']} "
                        f"von {gz['n']} Fotos (Mittel {gz['delta_mittel']:+.3f})")
            if sw["korrektur_m"] is not None: info.append(f"ausladung_korrektur: {a_max:.3f} -> {sw['korrektur_m']:.3f} m")
        elif sw and sw.get("gebaut") and sw["gebaut"]["n_schlechter"] >= bau_tor.MIN_FOTOS and sw["gebaut"]["n_schlechter"] > bau_tor.VERHAELTNIS * sw["gebaut"]["n_besser"]:
            # GEGENBELEG: an der GEBAUTEN Vorderlage fehlt die Fotokante in >= MIN_FOTOS Fotos (mehr als VERHAELTNIS x so oft wie sie da ist), und keine andere
            # Stufe hat eine eigene Vorderkante -> der Vorsprung ist durch keine Fotokante getragen (gemalte Linie, Fuge) -> Teil nicht so bauen
            gb = sw["gebaut"]
            gr.append(f"ausladung_ohne_vorderkante: {a_max:.3f} m gebaut, Vorderkante fehlt in {gb['n_schlechter']} von {gb['n']} Fotos (da in {gb['n_besser']}); "
                      f"keine Vorderlage {sw['stufen_m'][1]:.2f}..{sw['stufen_m'][-1]:.2f} m belegt (beste {sw['beste_m']:.3f} m: {sw['gegen_zufall']['grund']})")
        elif sw and sw.get("gegen_zufall"):
            # zu wenige/uneinige Fotos an den messbaren Vorderlagen (hohe Teile von unten, Gesims f00 k102929: 3 Fotos): weder Beleg noch Gegenbeleg -> Hinweis
            info.append(f"ausladung_uneinig: keine Vorderlage belegt, kein Gegenbeleg an der gebauten (beste {sw['beste_m']:.3f} m: {sw['gegen_zufall']['grund']})")
        elif len(trenn) >= bau_tor.MIN_FOTOS and widerlegt(bt):
            # 'flach besser' allein ist KEIN Gegenbeleg mehr (MM94): eine echte Leiste zeigt Vorderkante UND Wandanschluss - k102929 Gesims f00/f03 waren so rot
            info.append(f"ausladung_flach_besser: {a_max:.3f} m gebaut, flach besser auf {bt['n_schlechter']} von {len(trenn)} trennbaren Fotos "
                        f"(vor besser {bt['n_besser']}, Mittel {bt['delta_mittel']:+.3f}) - ohne Sweep-Messung kein Urteil")
        elif len(trenn) >= bau_tor.MIN_FOTOS and not bt["bauen"]:
            # weder belegt noch widerlegt: Hinweis (Fotos uneinig) - Messung 17.12.: als Kandidat 11 von 14 Teilen rot, darunter belegte Gesimse
            info.append(f"ausladung_ohne_beleg: {a_max:.3f} m gebaut, gepaart vor/flach auf {len(trenn)} trennbaren Fotos: {bt['grund']}")
        elif len(trenn) < bau_tor.MIN_FOTOS:
            # Fotos koennen 'vor' und 'flach' nicht trennen (Ausladung unter der Bildaufloesung): kein Beleg dafuer, aber auch keiner dagegen ->
            # nur Hinweis (Fotoauftrag: Schraegsicht), kein Phantom-Kandidat. Sonst waere jede kleine echte Leiste rot (Messung 17.12.: 7 von 14).
            info.append(f"ausladung_unmessbar: nur {len(trenn)} Fotos trennen vor/flach (>= {TRENN_FAKTOR} x Toleranz)")
    if hu and hu.get("belegt_z") and len(sehen) >= bau_tor.MIN_FOTOS and max(hu["ohne_oben_m"], hu["ohne_unten_m"]) >= HOEHE_OHNE_MIN_M and not gr:
        # HOEHE: das Teil ragt ueber seine aeusserste Fotokante hinaus (Gesims f01 k102929: obere ~0,8 m ohne Kante) -> belegte Hoehe = Fotokanten
        gr.append(f"hoehe_ohne_beleg: gebaut z {z_lo:.2f}..{z_hi:.2f}, Fotokanten nur z {hu['belegt_z'][0]:.2f}..{hu['belegt_z'][1]:.2f} "
                  f"(oben {hu['ohne_oben_m']:.2f} m, unten {hu['ohne_unten_m']:.2f} m ohne Kante, >= {HOEHE_OHNE_MIN_M} m)")
    if schweb_anteil >= SCHWEB_ANTEIL: gr.append(f"schwebend: {schweb_anteil:.0%} der Stichstrahlen mit Luecke > {SCHWEB_LUECKE_M} m hinter dem Teil (kein Wandanschluss)")
    if a_max < dmin and gr:
        # Stueck steht im STL weniger vor als das Druckmindestmass: im H0-Modell nicht als Teil sichtbar (Relief-/Sohlbank-Reste) -> nur Hinweis
        info += [f"unter Druckmass ({a_max:.3f} < {dmin:.3f} m): " + g for g in gr]; gr = []
    vs = [v.get("paar_vor", v["vor"]) - v.get("paar_flach", v["flach"]) for v in trenn.values()]
    return dict(kandidat=bool(gr) and not ausnahme, gruende=gr, hinweise=info, ausnahme=ausnahme, n_sehen=len(sehen), n_trennbar=len(trenn),
                existenz=None if exist is None else round(exist, 3), bau_tor=bt, sweep=sw, hoehe=hu, kanten_ohne_anteil=None if anteil_ohne is None else round(anteil_ohne, 3),
                teilkanten={nm.get(l_, l_): dict(beleg_ueber_zufall=round(m_, 3), proben=int(n_), fotos=k_) for l_, (m_, n_, k_) in kanten.items()},
                streuung_vor_minus_flach=round(float(np.subtract(*np.percentile(vs, [75, 25]))), 3) if len(vs) >= 2 else None)


# ------------------------------------------------------------------ Bild Foto | Modell
def bild_kandidat(AF, ray, cam, fk, proj, C, n, V, F_, titel, pfad, rv):
    P0 = fk["P0"]; H, W = P0["H"], P0["W"]; im = fk["im"].copy()
    pv, _ = proj(V); pf, _ = proj(F_)
    ok = np.isfinite(pv).all(1) & np.isfinite(pf).all(1)
    if ok.sum() < 2: return False
    # lange Teile: Ausschnitt um die Mitte (+-BILD_HALB_M), sonst ist die Ausladung im Bild nicht zu sehen
    mitte = np.median(V, axis=0); nahm = ok & (np.linalg.norm((V - mitte)[:, :2], axis=1) <= BILD_HALB_M)
    sel = nahm if nahm.sum() >= 2 else ok
    x0, y0 = np.nanmin(np.r_[pv[sel], pf[sel]], 0); x1, y1 = np.nanmax(np.r_[pv[sel], pf[sel]], 0)
    m = max(40, int(0.6 * max(x1 - x0, y1 - y0)))
    X0, Y0 = int(max(0, x0 - m)), int(max(0, y0 - m)); X1, Y1 = int(min(W, x1 + m)), int(min(H, y1 + m))
    if X1 - X0 < 20 or Y1 - Y0 < 20: return False
    # Modell-Render des Ausschnitts (schattiert nach Normale)
    import fotokanten_tor as FK
    O, D, Dc = FK.strahlen(np.asarray(cam["R"], float), np.asarray(cam["k"]["t"], float), P0["f"], P0["cx"] - X0, P0["cy"] - Y0, X1 - X0, Y1 - Y0)
    O = O - rv
    loc, ir, tri = ray.intersects_location(O, D, multiple_hits=False)
    ren = np.full(((Y1 - Y0) * (X1 - X0)), 235, np.uint8)
    if len(ir):
        nn = ray.mesh.face_normals[tri]; li = np.clip(np.abs(nn @ np.array([0.3, -0.5, 0.8]) / np.linalg.norm([0.3, -0.5, 0.8])), 0, 1)
        ren[ir] = (60 + 180 * li).astype(np.uint8)
    ren = cv2.cvtColor(ren.reshape(Y1 - Y0, X1 - X0), cv2.COLOR_GRAY2BGR)
    fo = im[Y0:Y1, X0:X1].copy(); fo2 = fo.copy()
    for (p, col) in ((pf, (255, 200, 0)), (pv, (0, 0, 255))):
        for x, y in p[ok]:
            cv2.circle(fo2, (int(round(x - X0)), int(round(y - Y0))), 1, col, -1)
            cv2.circle(ren, (int(round(x - X0)), int(round(y - Y0))), 1, col, -1)
    s = max(1.0, 360.0 / (Y1 - Y0)); s = min(s, 4.0)
    rs = lambda a: cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_NEAREST)
    row = np.hstack([rs(fo), np.full((rs(fo).shape[0], 6, 3), 255, np.uint8), rs(fo2), np.full((rs(fo).shape[0], 6, 3), 255, np.uint8), rs(ren)])
    kopf = np.full((44, row.shape[1], 3), 30, np.uint8)
    cv2.putText(kopf, titel[:150], (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(kopf, f"{cam['nr']} | Foto | Foto + rot=Teil wie gebaut, cyan=flach in der Wand | Modell", (6, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (200, 255, 200), 1, cv2.LINE_AA)
    cv2.imwrite(pfad, np.vstack([kopf, row]), [cv2.IMWRITE_JPEG_QUALITY, 85])
    return True


# ------------------------------------------------------------------ Hauptlauf
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--elemente", help="Ordner mit elemente.json (Standard: Ordner der objekt.json)")
    ap.add_argument("--daten", help="Datenordner mit fassade/fassaden.json (Standard /media/oem/scan/rc-park_daten/<objekt>)")
    ap.add_argument("--kameras_wie", help="abweichungen.json (kamera_liste) des Laufs: gleicher Fotosatz wie der Abweichungsfinder")
    ap.add_argument("--root"); ap.add_argument("--breite", type=int, default=BREITE_MESS)
    ap.add_argument("--seg_dir", help="SegFormer-Karten des Abweichungsfinders (<nr>.png + namen.json); Standard: <ordner von --kameras_wie>/../../finder/seg "
                    "bzw. <aus>/seg; fehlen sie, werden sie wie im Finder gerechnet (GPU)")
    ap.add_argument("--ausnahmen",help="Ausnahmen-Register (Standard <objektordner>/teil_beleg_ausnahmen.json)")
    ap.add_argument("--bilder", type=int, default=3, help="Bilder Foto|Modell je Kandidat (beste trennbare Fotos)")
    ap.add_argument("--alle_bilder", action="store_true", help="auch fuer belegte Teile Bilder schreiben (Sichtkontrolle)")
    ap.add_argument("--nur_werkzeug", help="nur Teile dieser Baustufe(n) pruefen (gestalt_quelle.werkzeug, Komma-Liste), z. B. linien_bauteile")
    a = ap.parse_args(argv)
    t0 = time.time()
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    import fotokanten_tor as FK, abweichungsfinder as AF
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = a.root or os.path.dirname(os.path.dirname(od))
    E = json.load(open(os.path.join(a.elemente or od, "elemente.json")))
    daten = a.daten or os.path.join("/media/oem/scan/rc-park_daten", os.path.basename(od))
    fas = json.load(open(os.path.join(daten, "fassade", "fassaden.json")))["fassaden"]
    aus_reg = ausnahmen_laden(a.ausnahmen or os.path.join(od, "teil_beleg_ausnahmen.json"))
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":                              # wie abweichungsfinder: Fassaden/Elemente im Rahmen nach Zentrierung
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    ray = RayMeshIntersector(mesh); dmin = druck_min()
    teile, nicht = teile_aus_elementen(E)
    if a.nur_werkzeug:                                                            # Bau-Tor (tools/linien_bau_tor.py): nur die Teile EINER Baustufe
        nw = set(a.nur_werkzeug.split(",")); teile = [t for t in teile if t.get("werkzeug") in nw]
    print(f"teil_beleg: {len(teile)} Vorsprung-Teile aus {len(E)} Elementen ({len(nicht)} ohne Lage), STL {os.path.basename(a.stl)}", flush=True)
    # Kameras
    if a.kameras_wie:
        wl = json.load(open(a.kameras_wie)); wl = wl if isinstance(wl, list) else (wl.get("kamera_liste") or wl.get("fotosatz"))
        alle_k = {c["nr"]: c for c in FK.kameras_waehlen(objp, obj, root, 100000, None)[0]}; kams = [alle_k[k] for k in wl if k in alle_k]
        print(f"  Kameras wie {a.kameras_wie}: {len(kams)} von {len(wl)} gefunden", flush=True)
    else:
        kams, n_alle, n_gross = AF.kameras_mit_modell(objp, obj, root, 0, None, mesh.bounds.T.copy(), mesh=None)
        print(f"  Kameras: {n_alle} registriert, {len(kams)} mit Modell gross im Bild", flush=True)
    if not kams: print("KEIN URTEIL: keine Kameras"); return 2
    seg_dir = a.seg_dir
    if seg_dir is None:
        kand_ = []
        if a.kameras_wie:
            kw = os.path.dirname(os.path.abspath(a.kameras_wie))
            kand_ += [os.path.join(kw, "seg"), os.path.join(os.path.dirname(kw), "seg"), os.path.join(kw, "..", "..", "..", "..", "finder", "seg")]
        kand_.append(os.path.join(a.aus, "seg"))
        seg_dir = next((os.path.normpath(p) for p in kand_ if os.path.exists(os.path.join(p, "namen.json"))), os.path.join(a.aus, "seg"))
    # Fremde Karten (Finder-Ordner) nur LESEN; fehlende Karten werden im EIGENEN Ausgabeordner gerechnet (Klassen-Absicherung 10: nie in fremde Laeufe schreiben)
    eigen = os.path.join(a.aus, "seg"); fehlt = [c for c in kams if not os.path.exists(os.path.join(seg_dir, c["nr"] + ".png"))]
    segnamen = {}
    if os.path.exists(os.path.join(seg_dir, "namen.json")): segnamen = {int(k): v for k, v in json.load(open(os.path.join(seg_dir, "namen.json"))).items()}
    if fehlt: segnamen = AF.seg_rechnen(fehlt, eigen, BREITE) or segnamen          # GPU, gleiche Arbeitsgroesse wie der Finder
    seg_dir = [seg_dir, eigen]
    print(f"  Verdecker-Maske: SegFormer {seg_dir[0]} ({len(kams) - len(fehlt)} Karten), {len(fehlt)} selbst gerechnet in {eigen}", flush=True)
    # Gestalt je Teil
    stuecke = []
    for ti, t in enumerate(teile):
        rh = fassaden_rahmen(fas, t["fassade"])
        if rh is None: t["urteil"] = dict(kandidat=False, gruende=[f"Fassade {t['fassade']} nicht in fassaden.json"]); continue
        st_ = teil_gestalt(ray, rh, t, dmin); t["stuecke"] = []
        if not st_: t["urteil"] = dict(kandidat=False, gruende=["nicht im STL (kein Vorsprung >= %.2f m an der Lage)" % PROT_MIN_M]); continue
        for si, st in enumerate(st_):
            sa, ng = schwebend(ray, rh, st); st.update(schweb_anteil=round(sa, 2), schweb_strahlen=ng)
            V, F_, R_, L = modellkanten_proben(rh, st); S_, Lz_, zs_ = hoehen_proben(rh, st)
            st.update(ti=ti, si=si, rahmen=rh, V=V, F=F_, R=R_, L=L, S=S_, Lz=Lz_, hoehe_zs=[round(float(z), 3) for z in zs_], je_foto={}); stuecke.append(st); t["stuecke"].append(st)
    print(f"  {len(stuecke)} Stuecke im STL, Laden {time.time() - t0:.0f} s", flush=True)
    # Fotos
    rv = np.asarray(kams[0]["k"].get("rahmen_verschiebung") or [0, 0, 0], float); n_f = 0
    for cam in kams:
        if np.linalg.norm(np.asarray(cam["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - rv) > 1e-6: continue
        fk = foto_kanten(AF, cam, a.breite, seg_dir, segnamen)
        if fk is None: continue
        n_f += 1; proj, C = kamera_projektion(cam, fk["P0"], rv)
        for st in stuecke:
            if not len(st["V"]): continue
            r = foto_messen_teil(ray, fk, proj, C, st["rahmen"][0], st["V"], st["F"], st["R"], st["L"], st["S"], st["Lz"])
            if "vor" in r: st["je_foto"][cam["nr"]] = r
    print(f"  {n_f} Fotos gemessen, {time.time() - t0:.0f} s", flush=True)
    # Urteil
    kand = []
    for t in teile:
        if "urteil" in t and not t.get("stuecke"): continue
        us = []
        for st in t["stuecke"]:
            au = aus_reg.get(ausnahme_schluessel(t))
            nm = {str(i): f"Kante z {z:.2f} (a {a_:.2f})" for i, (z, a_) in enumerate(st["knoten"])}
            nm.update({"100": f"Stirn u {st['u_a']:.2f}", "101": f"Stirn u {st['u_b']:.2f}"})
            st["urteil"] = urteil_teil(st["je_foto"], st["schweb_anteil"], st["a_max"], dmin, au, nm, hoehe_zs=st["hoehe_zs"], z_lo=st["z_lo"], z_hi=st["z_hi"])
            us.append(st["urteil"])
        t["urteil"] = dict(kandidat=any(u["kandidat"] for u in us), gruende=sorted({g.split(":")[0] for u in us for g in u["gruende"]}))
        if t["urteil"]["kandidat"]: kand.append(t)
    # Ausgabe
    os.makedirs(a.aus, exist_ok=True)
    def _st_json(st):
        return {k: v for k, v in st.items() if k not in ("V", "F", "R", "L", "S", "Lz", "rahmen", "ti", "si")}
    import hashlib
    out = dict(werkzeug="teil_beleg", stl=a.stl, stl_sha1=hashlib.sha1(open(a.stl, "rb").read()).hexdigest(), objekt=objp, kameras=len(kams), fotos_gemessen=n_f, laufzeit_s=round(time.time() - t0, 1),
               konstanten=dict(PROT_MIN_M=PROT_MIN_M, TOL_PX=TOL_PX, TRENN_FAKTOR=TRENN_FAKTOR, GLEICH_TOL=GLEICH_TOL, BREITE=a.breite, EXIST_MIN=EXIST_MIN, MIN_SICHT=MIN_SICHT, MAX_MPP=MAX_MPP,
                               SCHWEB_LUECKE_M=SCHWEB_LUECKE_M, SCHWEB_ANTEIL=SCHWEB_ANTEIL, ZUFALL_DZ_M=list(ZUFALL_DZ_M), MIN_FOTOS=bau_tor.MIN_FOTOS,
                               DELTA_MIN=bau_tor.DELTA_MIN, VERHAELTNIS=bau_tor.VERHAELTNIS, DMIN_M=round(dmin, 4), AUSLADUNG_STUFEN=list(AUSLADUNG_STUFEN),
                               KORREKTUR_MIN=KORREKTUR_MIN, SWEEP_TRENN=SWEEP_TRENN, HOEHE_SCHRITT_M=HOEHE_SCHRITT_M, HOEHE_OHNE_MIN_M=HOEHE_OHNE_MIN_M),
               anzahl=dict(teile=len(teile), stuecke=len(stuecke), kandidaten=len(kand), nicht_geprueft=len(nicht)),
               teile=[dict({k: v for k, v in t.items() if k != "stuecke"}, stuecke=[_st_json(s) for s in t.get("stuecke", [])]) for t in teile],
               nicht_geprueft=nicht)
    json.dump(out, open(os.path.join(a.aus, "teil_beleg.json"), "w"), indent=1, ensure_ascii=False, default=float)
    # Befunde im Finder-Format (Abweichungsliste)
    bef = []
    for t in kand:
        for st in t["stuecke"]:
            if not st["urteil"]["kandidat"]: continue
            n, d, o = st["rahmen"]; um = 0.5 * (st["u_a"] + st["u_b"]); zm = 0.5 * (st["z_lo"] + st["z_hi"])
            P = o + um * d + zm * np.array([0, 0, 1.0]) + (st["w_wand"] + st["a_max"]) * n
            bef.append(dict(art="teil_ohne_beleg", bauteil=t["name"], bauteil_id=t["idx"], fassade=t["fassade"], mitte=[round(float(x), 2) for x in P],
                            n_fotos=st["urteil"]["n_sehen"], n_trennbar=st["urteil"]["n_trennbar"], ausladung_m=st["a_max"], gruende=st["urteil"]["gruende"],
                            schwere=round(float((st["u_b"] - st["u_a"]) * max(st["a_max"], 0.0) * 10), 3), quelle="tools/teil_beleg.py"))
    json.dump(dict(werkzeug="teil_beleg", befunde=bef), open(os.path.join(a.aus, "teil_beleg_befunde.json"), "w"), indent=1, ensure_ascii=False)
    for t in teile:
        u = t.get("urteil") or {}
        for st in t.get("stuecke", []):
            su = st["urteil"]
            zeile = (f"{t['name'][:70]} | u {st['u_a']:.2f}..{st['u_b']:.2f} z {st['z_lo']:.2f}..{st['z_hi']:.2f} a {st['a_max']:.3f} | "
                     f"sehen {su['n_sehen']} trennbar {su['n_trennbar']} existenz {su['existenz']} gepaart {su['bau_tor']['delta_mittel']:+.3f} "
                     f"(besser {su['bau_tor']['n_besser']}/schlechter {su['bau_tor']['n_schlechter']}) schweb {st['schweb_anteil']:.2f}")
            print(("PHANTOM-KANDIDAT " if su["kandidat"] else "BELEGT ") + zeile + ((" | " + "; ".join(su["gruende"] + su.get("hinweise", []))) if su["gruende"] or su.get("hinweise") else ""), flush=True)
        if not t.get("stuecke"): print(f"NICHT_GEPRUEFT {t['name'][:70]} | {'; '.join(u.get('gruende', []))}", flush=True)
    # Bilder
    if a.bilder > 0:
        kd = {c["nr"]: c for c in kams}; nb = 0
        for t in teile:
            for st in t.get("stuecke", []):
                if not (st["urteil"]["kandidat"] or a.alle_bilder): continue
                fo = sorted(st["je_foto"].items(), key=lambda kv: (-kv[1].get("trennung_tol", 0), kv[1].get("mpp", 1)))[:a.bilder]
                for j, (nr, r) in enumerate(fo):
                    cam = kd[nr]; fk = foto_kanten(AF, cam, a.breite, seg_dir, segnamen); proj, C = kamera_projektion(cam, fk["P0"], rv)
                    tit = f"{'KANDIDAT' if st['urteil']['kandidat'] else 'belegt'} {t['name'][:60]} a {st['a_max']:.2f} | vor {r['vor']:.2f} flach {r['flach']:.2f} zuf {r.get('zufall')} trenn {r['trennung_px']} px"
                    p = os.path.join(a.aus, f"teil_beleg_{t['idx']:03d}_{st['si']}_{j}.jpg")
                    if bild_kandidat(AF, ray, cam, fk, proj, C, st["rahmen"][0], st["V"], st["F"], tit, p, rv): nb += 1
        print(f"  {nb} Bilder Foto|Modell in {a.aus}", flush=True)
    print(f"TEIL_BELEG: {len(kand)} Phantom-Kandidaten von {len(teile)} Teilen ({len(stuecke)} Stuecke), {len(nicht)} nicht geprueft, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
