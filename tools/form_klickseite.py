#!/usr/bin/env python3
"""form_klickseite.py - FORMVARIANTEN zur Auswahl per Einzelklick (14.12.2026, Plan G1 Traufe/Umgang + G2 Durchfahrt; Schwester von tools/ecken_klickseite.py).

Zweck: Bei Befunden, in denen die Fotokanten MEHRERE Formen stuetzen (Traufkante: 3 Sweep-Kandidaten; Umgang: offen/geschlossen/Pfostenzahl; Durchfahrt:
Tonne/flache Decke/Stirnbogen+Decke/Innenwand), zeigt die Seite je Variante dasselbe Foto mit der eingezeichneten Variante NEBENEINANDER (Beschriftung: was ist das,
was unterscheidet sie, woher kommt der Kandidat). Ein Tipp waehlt, 'Keine passt' und 'Foto taugt nicht' wie bei den Ecken. Export Schema form_wahl_v1,
Rueckleser tools/form_wahl_lesen.py (Schalter RCPARK_FORM_WAHL, Standard AUS).

KANDIDATEN NIE ERFUNDEN: nur aus den Mess-JSONs der Kette (audit/dach_profil.json traufe_foto.kandidaten = Kanten-Tiefen-Sweep, audit/umgang_auto.json = Fotokanten/
Pfosten-Punktwertung, audit/oeffnungen_auto.json innen_foto = Decken-/Laibungs-Sweep). Zu wenige echte Kandidaten (< 2) -> Bauteil ohne Seite, Zahl im Protokoll.
Fotos: dieselbe Fotowahl wie die Ecken (ecken_klickseite.sichtfotos_je_ecke: Sicht, Pose, Relevanz, Aufloesung, Lagebeleg an den Eckpunkten des Bauteils).

Aufruf: tools/py tools/form_klickseite.py --kurzkette <.../kurz_X/repo/modelle/schwabentor-1122> --bauteile traufe,umgang,durchfahrt [--seite -n] [--fid f00] --aus seite.html
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, tools/form_wahl_lesen.py, tools/test_form_klickseite.py"""
import sys, os, json, math, base64, hashlib, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
EXPORT_FORMAT = "form_wahl_v1"
PANEL_PX = 480        # px Breite eines Varianten-Bildes (Handy: zwei nebeneinander lesbar, Bild bei 46vw ~ 3x Pixeldichte scharf; 15.12. von 340: D4/D5 unterscheiden sich um 0,2 m = wenige px; Arbeitswert, Seite < 2 MB)
LINIE_PX = 3          # Linienstaerke sichtbar (verdeckt: 1 px gestrichelt); 15.12. von 2 - auf dem Handy bei 46vw sonst ~1 Geraetepixel
JPEG_Q = 68
MIN_VARIANTEN = 2     # unter dieser Zahl echter Kandidaten wird KEINE Auswahl angeboten (Zahl im Protokoll statt Erfindung)
MAX_VARIANTEN = 4
STIRN_MIN = 0.1       # m: kleinste Stirntiefe (= Zellraster ZELLE_M des Decken-Sweeps, durchfahrt_innen_fotos); 'Decke ab der Stirn' (Variante 2) wird so ausgedrueckt
UMG_PFOSTEN_MIN_PUNKTE = 0.0   # Pfostenzahl-Alternative nur mit gueltiger Punktwertung > diesem Wert (Beleg: umgang_auto pfosten_bewertung.gueltig)
FARBEN = {"a": (0, 140, 255), "b": (0, 220, 255), "c": (255, 120, 0), "d": (60, 220, 60), "e": (255, 0, 200)}   # BGR: orange, gelb, blau, gruen, magenta


def _sha(pfad): return hashlib.sha256(open(pfad, "rb").read()).hexdigest()
def _arr(p): return np.asarray(p, float)


def param_sha(p): return hashlib.sha256(json.dumps(p, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def var(id_, titel, unterschied, quelle, parameter, linien, frei=None):
    """Eine Variante: linien = [(name, farbcode, Nx3 Weltpunkte)]; parameter = was die Kettenstufe bei Wahl uebernimmt (Pruefsumme im Export).
    frei = Raum, den die Variante SELBST neu formt (Quader im Fassadenrahmen, dict o/d/n/u0/u1/w0/w1/z0/z1): Modelltreffer darin verdecken ihre Linien nicht
    (P-D 15.12.2026: die heutigen Modell-Innenwaende an der Stirnkante verdeckten die zurueckgesetzten Waende von D4/D5 - Kreisschluss gegen den alten Stand)."""
    return dict(id=id_, titel=titel, unterschied=unterschied, quelle=quelle, parameter=parameter, param_sha=param_sha(parameter), frei=frei,
                linien=[dict(name=n, farbe=f, pts=np.asarray(p, float).tolist()) for n, f, p in linien])


# ---------------------------------------------------------------------------- Kandidaten G1 Traufe
def varianten_traufe(dp, seite):
    """Traufkante je Sweep-Kandidat (traufe_aus_fotos: a = Abstand von der Wandebene, z) der Seite. -> (Varianten, Lagepunkte, Hinweis)."""
    import traufe_aus_fotos as TA
    E = (dp.get("traufe_foto") or {}).get("seiten", {}).get(seite)
    if not E or not E.get("kandidaten"): return [], [], f"Seite {seite}: keine Traufkandidaten im Sweep"
    o = _arr(dp["o"]); e, t, h, hl = TA.rahmen(dp, seite); S = np.linspace(-hl, hl, 24)
    def kante(a, z): return np.c_[o + (h + a) * e + S[:, None] * t, np.full(len(S), z)]
    wand = kante(E["a_wand"], E["z_wand"])
    V = []; gewaehlt = (E.get("a_aussen"), E.get("z_oben"))
    for i, (a, z, st) in enumerate(E["kandidaten"][:MAX_VARIANTEN]):
        ist = (abs(a - gewaehlt[0]) < 1e-6 and abs(z - gewaehlt[1]) < 1e-6)
        V.append(var(f"T{i + 1}", f"Traufkante {a:+.2f} m vor der Wand, z {z:.2f}", ("Das ist die aeusserste bestaetigte Kante: die Kette nimmt sie heute. " if ist else "Anderer Kantenkandidat des Sweeps (nicht die Kette). ")
                     + f"Staerke {st:.1f} x Median; Ueberstand {a - E['a_wand']:.2f} m ueber dem Wandanschluss.",
                     f"audit/dach_profil.json traufe_foto.seiten[{seite}].kandidaten[{i}] ({E.get('fotos')} Fotos)", dict(seite=seite, a=a, z=z, staerke=st, a_wand=E["a_wand"], z_wand=E["z_wand"], kette_waehlt=ist),
                     [("Wandanschluss", "c", wand), ("Traufkante", "a", kante(a, z))]))
    P = [kante(E["a_wand"], E["z_wand"])[0], kante(E["a_wand"], E["z_wand"])[-1]] + [kante(a, z)[k] for a, z, _ in E["kandidaten"][:MAX_VARIANTEN] for k in (0, -1)]
    return V, np.array(P).tolist(), ""


# ---------------------------------------------------------------------------- Kandidaten G1 Umgang
def _kanten_waende(U, oe):
    """Ecken-Polygon -> je Kante die Wand-ID (f00..): parallele Wand mit kleinstem Abstand (oeffnungen_auto o/d/n)."""
    C = [_arr(c) for c in U["ecken"]]; out = []
    for i in range(len(C)):
        a, b = C[i], C[(i + 1) % len(C)]; dv = b - a; dv /= max(np.linalg.norm(dv), 1e-9); m = (a + b) / 2; best = None
        for fid, F in oe.items():
            if not (isinstance(F, dict) and "o" in F and "d" in F): continue
            if abs(float(dv @ _arr(F["d"]))) < 0.9: continue
            ab = abs(float((m - _arr(F["o"])) @ _arr(F["n"])))
            if best is None or ab < best[0]: best = (ab, fid)
        out.append((a, b, best[1] if best else None))
    return out


def varianten_umgang(U, oe):
    """Umgang: offen mit Kettenzahl, offen mit bester gueltiger Punktwertung (nur wenn je Wand abweichend), geschlossen (kein Umgang). -> (Varianten, Lagepunkte, Hinweis)."""
    if not U.get("gefunden") or U.get("z0") is None: return [], [], "umgang_auto: kein Umgang gefunden"
    z0, z1 = float(U["z0"]), float(U["z1"]); K = _kanten_waende(U, oe); W = {w["id"]: w for w in U["waende"]}
    def zahl_kette(fid): return (W.get(fid) or {}).get("pfosten")
    def zahl_beste(fid):
        pb = (W.get(fid) or {}).get("pfosten_bewertung") or {}; g = {int(k): v["punkte"] for k, v in pb.items() if v.get("gueltig") and v["punkte"] > UMG_PFOSTEN_MIN_PUNKTE}
        return max(g, key=g.get) if g else None
    def zeichnen(zahl_fn, name):
        L = []
        for a, b, fid in K:
            n = zahl_fn(fid)
            L.append((f"Umgang unten {fid}", "a", np.array([[*a, z0], [*b, z0]]))); L.append((f"Umgang oben {fid}", "b", np.array([[*a, z1], [*b, z1]])))
            for k in (np.linspace(0.04, 0.96, int(n)) if n else []): p = a + (b - a) * k; L.append((f"Pfosten {fid}", "c", np.array([[*p, z0], [*p, z1]])))
        return L
    V = []
    V.append(var("U1", "Offener Umgang, Pfostenzahl wie die Kette", f"Rueckgesprungener Laufgang z {z0:.2f}-{z1:.2f}; Pfosten je Wand {[zahl_kette(f) for _, _, f in K]} (Kette baut so, pfosten_je_seite {U.get('pfosten_je_seite')}). Pfostenlage gleichmaessig (ANNAHME, nur die Zahl ist gemessen).",
                 "audit/umgang_auto.json (Fotokanten, Mehrheit je Wand)", dict(umgang="offen", z0=z0, z1=z1, pfosten={f: zahl_kette(f) for _, _, f in K}), zeichnen(zahl_kette, "U1")))
    ab = [(f, zahl_kette(f), zahl_beste(f)) for _, _, f in K if zahl_beste(f) is not None and zahl_beste(f) != zahl_kette(f)]
    if ab:
        pf = {f: (zahl_beste(f) or zahl_kette(f)) for _, _, f in K}
        V.append(var("U2", "Offener Umgang, Pfostenzahl nach bester Punktwertung", "Gleich wie 1, aber Pfostenzahl je Wand = hoechste gueltige Punktwertung (Treffer/Fehlt/Extra) statt Kettenwert: " + ", ".join(f"{f} {a} statt {b}" for f, b, a in ab) + ".",
                     "audit/umgang_auto.json waende[].pfosten_bewertung (gueltig, Punkte)", dict(umgang="offen", z0=z0, z1=z1, pfosten=pf), zeichnen(lambda f: pf.get(f), "U2")))
    L3 = []
    for a, b, fid in K: L3.append((f"Wandoberkante {fid}", "b", np.array([[*a, z1], [*b, z1]])))
    V.append(var("U3", "Kein Umgang: geschlossene Wand bis zur Traufe", f"Wand laeuft bis z {z1:.2f} durch (Fries/Traufkasten), kein Rueckversprung, keine Pfosten (Prueffrage: Plan KET167 - ist der Umgang je Seite ueberhaupt fotobelegt?). Die Kette hat den Umgang aus {U.get('fotos_gut')} Fotos; Oberkante: {U.get('oberkante_quelle')}.",
                 "umgang_auto.json (Gegenhypothese: Durchblick-Probe)", dict(umgang="geschlossen", z0=z0, z1=z1), L3))
    P = [[*c, z1] for c in U["ecken"]] + [[*c, z0] for c in U["ecken"]]
    return V, P, ""


# ---------------------------------------------------------------------------- Kandidaten G2 Durchfahrt
def ruecksprung_gepoolt(oe, fid):
    """Lage der Innenwaende der Durchfahrt von fid AUS DEN FOTOS BEIDER STIRNSEITEN (P-D 15.12.2026; gepaarte Messung D4: links 0,55 m kam aus nur 2 Fotos
    mit Streuung 0,25/0,50 m, Finder-Kasten 8,22 -> 11,33). Je Referenzfoto des laibung_sweep (innen_foto.waende.*.je_foto, auch ohne Zellen-Urteil)
    ein Wert delta hinter der Stirnkante SEINER Fassade -> Weltpunkt in halber Torwegtiefe -> u im Rahmen von fid; je physischer Wand (u < / > Mitte)
    Median ueber alle Fotos, Streuung = MAD der Fotowerte. Belegt nur mit >= gestalt_quelle.MIN_FOTOS Fotos.
    -> {links|rechts: dict(u, delta (hinter der Stirnkante von fid, nach aussen positiv), mad, spanne, n_fotos, fotos)} | {seite: dict(fehlt=grund)}."""
    import gestalt_quelle as GQ
    def rahmen(f):
        F = oe.get(f) or {}; x = next((s_ for s_ in F.get("oeffnungen", []) if s_.get("durchfahrt") and s_.get("innen_foto")), None)
        return (None if x is None else (_arr(F["o"]), _arr(F["d"]), _arr(F["n"]), x))
    R0 = rahmen(fid)
    if R0 is None: return {}
    o, d, n, x = R0; hb = x["breite"] / 2; uc = x["u"]; T = float((x.get("innen") or {}).get("dicke") or 2 * float(x.get("tiefe_m") or 5.9))
    werte = {"links": [], "rechts": []}
    for f in [fid] + ([x["gegen"]] if x.get("gegen") and x.get("gegen") != fid else []):
        Rf = rahmen(f)
        if Rf is None: continue
        of, df, nf_, xf = Rf; hbf = xf["breite"] / 2
        for nm, s_ in (("links", -1), ("rechts", 1)):
            for foto, v in (((xf["innen_foto"].get("waende") or {}).get(nm) or {}).get("je_foto") or {}).items():
                p = of + (xf["u"] + s_ * (hbf + float(v["delta"]))) * df - (T / 2) * nf_; u = float((p - o) @ d)
                werte["links" if u < uc else "rechts"].append((u, f"{f}:{foto}", float(v.get("mad") or 0.0)))
    erg = {}
    for nm, s_ in (("links", -1), ("rechts", 1)):
        W_ = werte[nm]
        if len(W_) < GQ.MIN_FOTOS: erg[nm] = dict(fehlt=f"nur {len(W_)} Fotos mit Wandtreffern (< {GQ.MIN_FOTOS})", n_fotos=len(W_)); continue
        us = np.array([w[0] for w in W_]); m = float(np.median(us)); kante = uc + s_ * hb
        erg[nm] = dict(u=round(m, 3), delta=round(s_ * (m - kante), 3), mad=round(float(np.median(np.abs(us - m))), 3), spanne=[round(float(us.min()), 3), round(float(us.max()), 3)],
                       n_fotos=len(W_), fotos=[dict(foto=w[1], u=round(w[0], 3), mad_im_foto=w[2]) for w in W_])
    return erg


def varianten_durchfahrt(oe, fid):
    """Durchfahrt (Stirn der Seite fid): Tonne / flache Decke durchgehend / Stirnbogen + flache Decke / ... + Innenwand zurueck. -> (Varianten, Lagepunkte, Hinweis)."""
    import durchfahrt_pruefen as DP
    F = oe.get(fid) or {}; x = next((s for s in F.get("oeffnungen", []) if s.get("durchfahrt") and s.get("innen_foto")), None)
    if not x: return [], [], f"{fid}: keine Durchfahrt mit Innenmessung (innen_foto)"
    B = x["innen_foto"]; I = x.get("innen") or {}
    if not (B.get("ok") and B.get("art") == "flach" and I.get("decke")): return [], [], f"{fid}: Innenmessung nicht flach/ok ({B.get('grund') or B.get('art')}) - keine zweite Form belegt"
    o, d, n = _arr(F["o"]), _arr(F["d"]), _arr(F["n"]); hb = x["breite"] / 2; uc = x["u"]; k, s = x["kaempfer"], x["scheitel"]; form = x.get("form")
    T = min(float(x.get("tiefe_m") or 5.9), 6.0); decke = float(I["decke"]); sv = float(I.get("stirn_vorn") or 0.75); ul, ur = float(I["u_links"]), float(I["u_rechts"])
    def W(u, w, z):
        u = np.atleast_1d(np.asarray(u, float)); w = np.broadcast_to(np.asarray(w, float), u.shape); z = np.broadcast_to(np.asarray(z, float), u.shape)
        return np.c_[o[None, :] + u[:, None] * d[None, :] - w[:, None] * n[None, :], z]
    A = np.linspace(-hb, hb, 28); ZB = DP._bogen_z(form, hb, k, s, A)
    def bogen(w): return W(uc + A, w, ZB)
    def deckenrahmen(w0, w1):
        return [("Decke", "b", W([ul, ur, ur, ul, ul], [w0, w0, w1, w1, w0], decke))]
    Td = float(I.get("dicke") or 2 * T)
    def raum(ql, qr):                                                            # Raum, den D3/D4/D5 neu formen: Torweg hinter der Stirn bis zur Decke (Modell-Innenwaende/-decke darin verdecken nicht)
        return dict(o=o.tolist(), d=d.tolist(), n=n.tolist(), u0=min(ql, ul), u1=max(qr, ur), w0=sv, w1=Td, z0=0.0, z1=decke)
    def innenwaende(ql, qr):                                                     # Innenwand je Seite: Fusslinie + Linie auf Kaempferhoehe (D3/D4/D5 gleich gezeichnet, vergleichbar)
        return [("Wand links", "d", W([ql, ql], [sv, T], 0.0)), ("Wand rechts", "d", W([qr, qr], [sv, T], 0.0)),
                ("Wand links oben", "d", W([ql, ql], [sv, T], k)), ("Wand rechts oben", "d", W([qr, qr], [sv, T], k))]
    wl = (B.get("waende") or {}).get("links") or {}; wr = (B.get("waende") or {}).get("rechts") or {}
    ruck_l = float(wl["wand"]) if wl.get("ok") and wl.get("art") == "ruecksprung" else None; ruck_r = float(wr["wand"]) if wr.get("ok") and wr.get("art") == "ruecksprung" else None
    V = []
    V.append(var("D1", "Tonnengewoelbe durchgehend", f"Der Spitzbogen der Stirn laeuft als Gewoelbe {T:.1f} m in die Tiefe (so baut die Kette, wenn die Innenform nicht gemessen ist; Bogen z {k:.2f}-{s:.2f}).", "durchfahrt_innen_fotos: Gegenhypothese 'gewoelbe' (Bogenlinie durchgezogen)",
                 dict(fid=fid, art="gewoelbe", tiefe=T), [("Stirnbogen", "a", bogen(0.0)), ("Bogen hinten", "c", bogen(T)), ("Scheitel", "b", W([uc, uc], [0, T], s)), ("Kaempfer links", "b", W([uc - hb, uc - hb], [0, T], k)), ("Kaempfer rechts", "b", W([uc + hb, uc + hb], [0, T], k))]))
    V.append(var("D2", f"Flache Balkendecke durchgehend (z {decke:.2f})", f"Decke liegt flach auf z {decke:.2f} ({decke - s:.2f} m ueber dem Bogenscheitel), von der Stirn an. Messung: {I.get('gestalt_quelle', {}).get('n_fotos')} Fotos, Streuung +-{B.get('decke_mad')} m.",
                 "durchfahrt_innen_fotos innen_foto: Decken-Sweep art flach", dict(fid=fid, art="flach", decke=decke, stirn_vorn=STIRN_MIN, waende=None), [("Stirnbogen", "a", bogen(0.0))] + deckenrahmen(STIRN_MIN, T)))
    V.append(var("D3", f"Stirnbogen {sv:.2f} m tief, dahinter flache Decke", f"Nur die Stirn ist ein Bogen ({sv:.2f} m dick, Messung), dahinter flache Decke z {decke:.2f}: so baut die Kette heute (x['innen']); Innenwaende buendig mit der Stirnkante.",
                 "durchfahrt_innen_fotos innen: decke + stirn_vorn", dict(fid=fid, art="flach", decke=decke, stirn_vorn=sv, waende=None), [("Stirnbogen", "a", bogen(0.0)), ("Bogen Stirnende", "c", bogen(sv))] + deckenrahmen(sv, T) + innenwaende(ul, ur), frei=raum(ul, ur)))
    if ruck_l or ruck_r:
        ql = ul - ruck_l if ruck_l else ul; qr = ur + ruck_r if ruck_r else ur
        L = [("Stirnbogen", "a", bogen(0.0)), ("Bogen Stirnende", "c", bogen(sv)), ("Decke", "b", W([ql, qr, qr, ql, ql], [sv, sv, T, T, sv], decke)),
            ] + innenwaende(ql, qr)
        V.append(var("D4", "Wie 3, Innenwand zurueckgesetzt", "Wie Variante 3, aber die Innenwaende springen hinter der Stirn zurueck (" + ", ".join(t for t in ((f"links {ruck_l:.2f} m" if ruck_l else ""), (f"rechts {ruck_r:.2f} m" if ruck_r else "")) if t) + "), die Laibung ist also dicker.",
                     "durchfahrt_innen_fotos laibung_sweep (waende.ok ruecksprung)", dict(fid=fid, art="flach", decke=decke, stirn_vorn=sv, waende=dict(links=ql, rechts=qr)), L, frei=raum(ql, qr)))
    RG = ruecksprung_gepoolt(oe, fid); gl, gr = RG.get("links") or {}, RG.get("rechts") or {}
    if "u" in gl and "u" in gr:                                                  # D5 (P-D 15.12.): Innenwaende aus den Fotos BEIDER Stirnseiten, je Seite eigener Wert
        ql, qr = gl["u"], gr["u"]
        def _t(nm_, g_): return f"{nm_} {g_['delta']:+.2f} m (Median {g_['n_fotos']} Fotos, Streuung +-{g_['mad']:.2f} m)"
        L = [("Stirnbogen", "a", bogen(0.0)), ("Bogen Stirnende", "c", bogen(sv)), ("Decke", "b", W([ql, qr, qr, ql, ql], [sv, sv, T, T, sv], decke)),
            ] + innenwaende(ql, qr)
        V.append(var("D5", "Wie 3, Innenwaende je Seite aus allen Fotos gemessen", "Wie Variante 3; die Innenwaende stehen dort, wo die Fotos BEIDER Torseiten sie sehen: " + _t("links", gl) + ", " + _t("rechts", gr) + " hinter der Stirnkante.",
                     "durchfahrt_innen_fotos je_foto (laibung_sweep je Referenzfoto, beide Stirnseiten) -> form_klickseite.ruecksprung_gepoolt",
                     dict(fid=fid, art="flach", decke=decke, stirn_vorn=sv, waende=dict(links=ql, rechts=qr), ruecksprung=dict(links=gl["delta"], rechts=gr["delta"])), L, frei=raum(ql, qr)))
    # D6 Zwischenbogen (innerer Spitzbogen mitten im Torweg, im Foto IMG_20261128_120803 sichtbar) wird NICHT angeboten: keine Stufe misst ihn. Der Decken-Sweep
    # misst waagrechte Ebenen (Kurzkette kurz_20261215_100344, f00 Zeilen 0,4-8,9 m: in keiner Zeile Mehrheit 'bogenhaft'), der Wand-Sweep Ebenen laengs der
    # Achse; eine Bogenstirn QUER zur Achse (Lage w, Breite, Scheitel) misst niemand, und der Generator baut keinen. Erst Messung (>= MIN_FOTOS Fotos), dann Variante.
    # Sichtpruefung 15.12.: der 'innere Spitzbogen' in IMG_20261128_120803 und 113602 deckt sich mit dem projizierten Stirnbogen der GEGENSEITE f01 (Ausfahrt, schon im Modell).
    hw = "Zwischenbogen (innerer Spitzbogen im Torweg) nicht angeboten: keine Stufe misst ihn (Decken-Sweep waagrecht, Wand-Sweep laengs; Bogenstirn quer zur Achse ungemessen)."
    P = [W(uc - hb, 0.0, 0.0)[0], W(uc + hb, 0.0, 0.0)[0], W(uc - hb, 0.0, k)[0], W(uc + hb, 0.0, k)[0], W(uc, 0.0, s)[0]]
    return V, np.array(P).tolist(), hw


# ---------------------------------------------------------------------------- Bild je (Foto, Variante)
def _px(K, X): import ecken_klickseite as KS; return KS.projiziere(K, X)


def _tiefen(K, X):
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; return (np.asarray(X, float) @ R.T + np.array(K["t"], float))[:, 2]


def _verdichten(P, schritt=None):
    """Polylinie -> Punkte im Abstand <= schritt (Standard STIRN_MIN = Zellraster des Decken-Sweeps), damit die Sicht je Linienstueck geprueft werden kann."""
    schritt = STIRN_MIN if schritt is None else schritt; P = np.asarray(P, float); out = [P[:1]]
    for a, b in zip(P[:-1], P[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / schritt))); out.append(a + (b - a) * (np.arange(1, k + 1) / k)[:, None])
    return np.vstack(out)


def linienpunkte(varianten, schritt=None, nur_unterschied=False):
    """Linien der Varianten verdichtet -> (N,3) Weltpunkte (Sichtprobe der Fotowahl). nur_unterschied: Linien, die in JEDER Variante gleich vorkommen (z. B. Stirnbogen),
    weglassen - ein Foto muss die Linien zeigen, in denen sich die Varianten UNTERSCHEIDEN (Blick in den Torweg: Stirn liegt hinter der Kamera, Decke davor)."""
    def sch(L): return json.dumps(np.round(np.asarray(L["pts"], float), 4).tolist())
    gemein = set.intersection(*[{sch(L) for L in v["linien"]} for v in varianten]) if (nur_unterschied and varianten) else set()
    T = [_verdichten(L["pts"], schritt) for v in varianten for L in v["linien"] if sch(L) not in gemein]
    return np.vstack(T) if T else linienpunkte(varianten, schritt)


def linien_mit_frei(varianten, schritt=None, nur_unterschied=False):
    """Wie linienpunkte, aber gruppiert nach frei-Raum der Variante -> [(Punkte, frei)] (Sichtprobe mit dem Raum, den die Variante neu formt)."""
    def sch(L): return json.dumps(np.round(np.asarray(L["pts"], float), 4).tolist())
    gemein = set.intersection(*[{sch(L) for L in v["linien"]} for v in varianten]) if (nur_unterschied and varianten) else set()
    G = [(np.vstack(T), v.get("frei")) for v in varianten for T in [[_verdichten(L["pts"], schritt) for L in v["linien"] if sch(L) not in gemein]] if T]
    return G if G else linien_mit_frei(varianten, schritt)


def ray_modell(mesh):
    import ecken_peilung as EP; return EP.ray_modell(mesh)


def modell_laden(stl):
    """STL des Kamerastands -> trimesh in Weltmetern (wie ecken_klickseite.sichtfotos_je_ecke)."""
    import fotokanten_tor as FT, trimesh
    m_ = FT.stl_laden(stl, 87 / 1000.0); m = trimesh.Trimesh(m_.vertices, m_.faces, process=True); m.merge_vertices(); return m


def _im_frei(P, fr, tol):
    """Weltpunkte P (N,3) im Quader fr (Fassadenrahmen o/d/n, u/w/z-Grenzen) +- tol?"""
    if not fr: return np.zeros(len(P), bool)
    o, d, n = (np.asarray(fr[q], float) for q in ("o", "d", "n")); u = (P[:, :2] - o) @ d; w = -((P[:, :2] - o) @ n); z = P[:, 2]
    return (u >= fr["u0"] - tol) & (u <= fr["u1"] + tol) & (w >= fr["w0"] - tol) & (w <= fr["w1"] + tol) & (z >= fr["z0"] - tol) & (z <= fr["z1"] + tol)


def punkte_sicht(K, X, ri=None, tol=None, frei=None):
    """SICHT JE LINIENPUNKT (15.12.2026, P-D): vorn (Tiefe > 0,5 m), im_bild, verdeckt (Strahl Kamera -> Punkt trifft das Modell um mehr als tol = tor_meter.METER_TOR vor
    dem Punkt; ohne Modell nie), frei = vorn & im_bild & nicht verdeckt. -> dict von Bool-Arrays."""
    import tor_meter as TM
    tol = TM.METER_TOR if tol is None else tol; X = np.atleast_2d(np.asarray(X, float)); z = _tiefen(K, X); vorn = z > 0.5
    uv = _px(K, X); W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
    im = vorn & np.isfinite(uv).all(1) & (uv[:, 0] >= 0) & (uv[:, 0] < W) & (uv[:, 1] >= 0) & (uv[:, 1] < H); ver = np.zeros(len(X), bool)
    if ri is not None and im.any():
        R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; C = -R.T @ np.array(K["t"], float); idx = np.where(im)[0]
        dv = X[idx] - C; L = np.linalg.norm(dv, axis=1); dv = dv / L[:, None]
        loc, ir, _ = ri.intersects_location(np.repeat(C[None], len(idx), 0), dv, multiple_hits=False)
        inf = _im_frei(np.atleast_2d(np.asarray(loc, float)), frei, tol) if len(loc) else []
        for j_, (p, i) in enumerate(zip(loc, ir)):
            if np.linalg.norm(p - C) < L[i] - tol and not inf[j_]: ver[idx[i]] = True
    return dict(vorn=vorn, im_bild=im, verdeckt=ver, frei=im & ~ver, uv=uv)


# ---------------------------------------------------------------------------- Belegfotos der Stufe (15.12.2026, P-D)
# Wo eine Kettenstufe ihre Belegfotos nennt (Daten-Zuordnung, kein Sonderfall in der Fotowahl): Pfad mit '*' = jedes Element/jeder Wert; Listen aus Namen oder Dicts mit 'foto'.
BELEG_FELDER = {"durchfahrt": ("fotos", "kameras_sicht.*.gewaehlt"), "umgang": ("waende.*.fotos",), "traufe": ("fotos",)}


def _feld(obj, teile):
    if not teile: yield obj; return
    k, rest = teile[0], teile[1:]
    if k == "*":
        for w in (obj.values() if isinstance(obj, dict) else obj if isinstance(obj, list) else []): yield from _feld(w, rest)
    elif isinstance(obj, dict) and k in obj: yield from _feld(obj[k], rest)


def belegnamen(bauteil, stufe):
    """Fotonamen, die die Stufe SELBST als Beleg fuer dieses Bauteil nutzt (BELEG_FELDER), Reihenfolge der Felder, ohne Doppel. -> (Namen, Quelle/Grund)."""
    out = []; felder = BELEG_FELDER.get(bauteil, ())
    for f in felder:
        for w in _feld(stufe or {}, f.split(".")):
            if not isinstance(w, list): continue
            for e in w:
                nm = e if isinstance(e, str) else (e.get("foto") if isinstance(e, dict) else None)
                if isinstance(nm, str) and nm not in out: out.append(nm)
    q = f"Stufenfelder {', '.join(felder)}" if out else f"Stufe nennt keine Fotonamen (Felder {', '.join(felder) or '-'}): Rueckfall auf die Punkt-Fotowahl"
    return out, q


def belegfotos_waehlen(fotos, varianten, n=3, ri=None, sicht_min=None, log=print):
    """FOTOWAHL AUS DEN BELEGFOTOS DER STUFE (15.12.2026, Klasse 'Fotowahl der Formseite kennt die Daten der Stufe nicht'): fotos = [{name,K,pfad,kamera_sha256}] der Stufe.
    Pose wie bei den Ecken (ecken_fotowahl.pose_filter: SfM schlecht / ohne Posenbeleg raus), dann SICHT auf die UNTERSCHEIDENDEN Variantenlinien: Anteil der Linienpunkte im Bild und
    unverdeckt (punkte_sicht) >= sicht_min (= durchfahrt_innen_fotos.SICHT_FREI_MIN, dasselbe Mass 'Anteil der Proben im Bild und frei' der Stufe). KEIN Punkt-Ecken-Lagebeleg und
    keine Stirnmitte im Bild noetig (Blick IN die Oeffnung: die Stirn liegt oft hinter/seitlich der Kamera). Rang = Sichtanteil. -> (Fotos mit sicht_anteil, info dict(zaehlung, zeile))."""
    import ecken_fotowahl as EF, durchfahrt_innen_fotos as DI
    sicht_min = DI.SICHT_FREI_MIN if sicht_min is None else sicht_min; XG = linien_mit_frei(varianten, nur_unterschied=True)
    ok, weg_pose = EF.pose_filter([(0, 0, 0, None, f["name"], f["K"], f["pfad"]) for f in fotos]); okn = {c[4] for c in ok}; rang = []; zu_wenig = []
    for f in fotos:
        if f["name"] not in okn: continue
        Ss = [punkte_sicht(f["K"], Xg, ri, frei=fr) for Xg, fr in XG]; a = float(np.concatenate([s_["frei"] for s_ in Ss]).mean())
        if a < sicht_min: zu_wenig.append((f["name"], round(a, 2))); continue
        rang.append(dict(f, sicht_anteil=round(a, 3), verdeckt_anteil=round(float(np.concatenate([s_["verdeckt"] for s_ in Ss]).mean()), 3)))
    rang.sort(key=lambda f: (-f["sicht_anteil"], f["name"])); wahl = rang[:n]
    z = dict(belegfotos=len(fotos), pose=len(weg_pose), zu_wenig_sicht=len(zu_wenig), sicht_ok=len(rang), gewaehlt=len(wahl))
    zeile = (f"Belegfotos der Stufe {len(fotos)} -> Pose verworfen {len(weg_pose)} -> Sicht auf die Linien < {sicht_min:.2f} verworfen {len(zu_wenig)}"
             f" ({'Modell-Verdeckung AN' if ri is not None else 'Verdeckung AUS: kein Modell'}) -> {len(rang)} mit Sicht -> {len(wahl)} gewaehlt")
    log("FORMSEITE " + zeile)
    return wahl, dict(zaehlung=z, zeile=zeile, verworfen_pose=[w[:2] for w in weg_pose], zu_wenig_sicht=zu_wenig)


def variante_zeichnen(bgr, K, fenster, sf, v, breite=PANEL_PX, ri=None):
    """Ausschnitt mit den Linien der Variante: Linien hinter der Kamera abgeschnitten; mit Modell (ri) je Linienpunkt Sichtpruefung - verdeckte Stuecke (hinter Wand/Fassade)
    nur duenn GESTRICHELT, sichtbare durchgezogen (15.12.2026: Decke wurde sonst ueber den Bogen auf die Fassade gezeichnet). -> BGR-Bild (Breite `breite`)."""
    x0, y0, x1, y1 = fenster; s = breite / float(bgr.shape[1]); im = cv2.resize(bgr, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); f = s / sf
    for L in v["linien"]:
        P = _verdichten(L["pts"]); S = punkte_sicht(K, P, ri, frei=v.get("frei")); uv = S["uv"]; col = FARBEN.get(L["farbe"], (0, 255, 255))
        gut = (_tiefen(K, P) > 0.3) & np.isfinite(uv).all(1) & (np.abs(uv).max(1) < 1e6); q = np.c_[(uv[:, 0] - x0) * f, (uv[:, 1] - y0) * f]
        for i in range(len(P) - 1):
            if not (gut[i] and gut[i + 1]): continue
            a, b = tuple(np.round(q[i]).astype(int)), tuple(np.round(q[i + 1]).astype(int))
            if S["verdeckt"][i] or S["verdeckt"][i + 1]:
                if i % 2 == 0: cv2.line(im, a, b, col, max(1, LINIE_PX - 2), cv2.LINE_AA)          # gestrichelt: jedes zweite Stueck, duenn
            else: cv2.line(im, a, b, col, LINIE_PX, cv2.LINE_AA)
    return im


def bauteil_daten(bauteil_id, titel, frage, varianten, lagepunkte, fotos, qualitaet=JPEG_Q, ri=None, log=print):
    """Seitendaten eines Bauteils: je Foto ein Fenster um die Variantenpunkte VOR der Kamera und im Bild, je Variante ein Bild. fotos: [{name,K,pfad,kamera_sha256,weitere}].
    15.12.2026: ein Foto faellt nicht mehr weg, nur weil ein Teil der Linien hinter der Kamera liegt (Blick in den Torweg); weg nur mit < 2 Punkten im Bild (gezaehlt)."""
    import ecken_klickseite as KS
    allp = np.vstack([np.asarray(L["pts"], float) for v in varianten for L in v["linien"]] + [np.asarray(lagepunkte, float)]); fl = []; weg = 0
    for f in fotos:
        K = f["K"]; s = punkte_sicht(K, allp)
        if s["im_bild"].sum() < 2: weg += 1; continue
        uv = s["uv"][s["im_bild"]]; crop, win, im, sf = KS.ausschnitt_bild(K, f["pfad"], uv); bilder = []
        for v in varianten:
            r = variante_zeichnen(crop, K, win, sf, v, ri=ri); ok, buf = cv2.imencode(".jpg", r, [cv2.IMWRITE_JPEG_QUALITY, qualitaet]); bilder.append(base64.b64encode(buf.tobytes()).decode())
        fl.append(dict(name=f["name"], foto_sha256=_sha(f["pfad"]), kamera_sha256=f.get("kamera_sha256", ""), bilder=bilder, weitere=bool(f.get("weitere")), sicht_anteil=f.get("sicht_anteil")))
    if weg: log(f"FORMSEITE {bauteil_id}: {weg} Foto(s) ohne Linienpunkte im Bild nicht gezeigt")
    return dict(id=bauteil_id, titel=titel, frage=frage, fotos=fl, varianten=[{k: v[k] for k in ("id", "titel", "unterschied", "quelle", "parameter", "param_sha")} for v in varianten])


# ---------------------------------------------------------------------------- Seite
def seite_bauen(bauteile, aus, kamera_bezug="", hinweise=None):
    D = dict(format=EXPORT_FORMAT, kamera_bezug=kamera_bezug, bauteile=bauteile, hinweise=hinweise or [])
    seite_id = hashlib.sha256(json.dumps([[b["id"], [f["foto_sha256"] for f in b["fotos"]], [v["param_sha"] for v in b["varianten"]]] for b in bauteile]).encode()).hexdigest()[:12]; D["seite_id"] = seite_id
    html = HTML.replace("__DATEN__", json.dumps(D, ensure_ascii=False).replace("</", "<\\/"))
    open(aus, "w").write(html); return dict(bytes=len(html.encode()), seite_id=seite_id)


HTML = r"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Formwahl</title>
<style>
body{font-family:system-ui,sans-serif;margin:0;background:#202428;color:#eee;font-size:15px}
h1{font-size:18px;margin:0;padding:10px 12px;background:#111}
.bt{margin:14px 8px;padding:8px;background:#2a3036;border-radius:8px}
.bt h2{font-size:17px;margin:2px 0 4px}.frage{color:#ffd54a;margin:2px 0 8px}
.leg{margin:6px 0;padding:6px;border-left:6px solid #666;background:#262b30}.leg.sel{border-color:#4cd964;background:#23382a}.leg b{font-size:15px}.leg small{color:#aab}
.zeile{margin:10px 0;padding:6px;background:#1c2024;border-radius:6px}.zeile.weg{opacity:.35}
.pan{display:flex;flex-wrap:wrap;gap:6px}.p{border:3px solid #555;border-radius:4px;cursor:pointer;background:#000;flex:0 0 auto}.p.sel{border-color:#4cd964}
.p img{display:block;width:__PW__px;max-width:46vw;height:auto}.p div{font-size:13px;padding:3px 4px;background:#111}
button{font-size:15px;padding:8px 12px;margin:4px 6px 4px 0;border-radius:6px;border:1px solid #777;background:#333;color:#eee}button.on{background:#7a2a2a}
#aus{width:96%;height:90px;font-size:12px}.farbe{display:inline-block;width:20px;height:5px;margin:0 4px 2px 8px}
</style></head><body><h1>Form waehlen: Foto + eingezeichnete Variante</h1>
<div style="padding:8px 12px;color:#bbb">Je Bauteil: dieselbe Aufnahme mit jeder Variante nebeneinander. Antippe die Variante, deren farbige Linien den sichtbaren Kanten im Foto folgen. Passt keine, oder taugt ein Foto nicht (verdeckt/unscharf), die Tasten nutzen. Unten: Wahl speichern.
Gestrichelt = Linie liegt laut Modell hinter einer Wand (nicht sichtbar). Linien: <span class="farbe" style="background:#ff8c00"></span>Hauptkante <span class="farbe" style="background:#ffdc00"></span>Oberkante/Decke <span class="farbe" style="background:#0078ff"></span>Wand/Stirnende <span class="farbe" style="background:#3cdc3c"></span>Innenwand</div>
<div id="wurzel"></div><div style="padding:8px"><button id="speichern">Text kopieren</button><span id="msg"></span><br><textarea id="aus" readonly></textarea></div>
<script>
const D=__DATEN__;const S={};
function el(t,c,h){const e=document.createElement(t);if(c)e.className=c;if(h!==undefined)e.innerHTML=h;return e}
function esc(s){return String(s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}
function zeichne(){const W=document.getElementById('wurzel');W.innerHTML='';D.bauteile.forEach((b,bi)=>{
 const s=S[b.id]=S[b.id]||{wahl:null,grund:null,klicks:[],verw:{}};const bt=el('div','bt');bt.appendChild(el('h2','',esc(b.titel)));bt.appendChild(el('div','frage',esc(b.frage)));if(b.filter_zeile)bt.appendChild(el('small','',esc(b.filter_zeile)));
 b.varianten.forEach((v,vi)=>{const l=el('div','leg'+(s.wahl===v.id?' sel':''),'<b>Variante '+(vi+1)+': '+esc(v.titel)+'</b><br>'+esc(v.unterschied)+'<br><small>Quelle: '+esc(v.quelle)+'</small>');bt.appendChild(l)});
 b.fotos.forEach((f,fi)=>{const z=el('div','zeile'+(s.verw[fi]?' weg':''));z.appendChild(el('div','','<small>Foto '+esc(f.name)+(f.weitere?' (weiteres Foto)':'')+'</small>'));const p=el('div','pan');
  b.varianten.forEach((v,vi)=>{const d=el('div','p'+(s.wahl===v.id?' sel':''));d.appendChild(el('img'));d.firstChild.src='data:image/jpeg;base64,'+f.bilder[vi];d.appendChild(el('div','','Variante '+(vi+1)+': '+esc(v.titel)));d.onclick=()=>{if(!s.verw[fi])waehle(b,s,v.id,f)};p.appendChild(d)});
  z.appendChild(p);const t=el('button',s.verw[fi]?'on':'',s.verw[fi]?'Doch verwenden':'Foto taugt nicht');t.onclick=()=>{s.verw[fi]=!s.verw[fi];if(s.verw[fi]&&s.klicks.length&&s.klicks[s.klicks.length-1].foto===f.name){s.wahl=null;s.klicks=[]}zeichne()};z.appendChild(t);bt.appendChild(z)});
 const k=el('button',s.grund==='keine_passt'?'on':'',s.grund==='keine_passt'?'Keine passt (aktiv) - zuruecknehmen':'Keine Variante passt');k.onclick=()=>{if(s.grund==='keine_passt'){s.grund=null}else{s.grund='keine_passt';s.wahl=null;s.klicks=[]}zeichne()};bt.appendChild(k);
 const st=el('div','', s.wahl?'<b style="color:#4cd964">Gewaehlt: '+esc(b.varianten.find(v=>v.id===s.wahl).titel)+'</b>':(s.grund?'<b style="color:#ff8a8a">Keine passt</b>':'<i>noch keine Wahl</i>'));bt.appendChild(st);W.appendChild(bt)})}
function waehle(b,s,id,f){s.wahl=id;s.grund=null;if(f)s.klicks.push({foto:f.name,foto_sha256:f.foto_sha256,kamera_sha256:f.kamera_sha256,variante:id,zeit:new Date().toISOString()});zeichne()}
function export_(){const w=[];const verw=[];D.bauteile.forEach(b=>{const s=S[b.id]||{wahl:null,grund:null,klicks:[],verw:{}};b.fotos.forEach((f,fi)=>{if(s.verw[fi])verw.push({bauteil:b.id,foto:f.name,foto_sha256:f.foto_sha256})});
 const kl=s.klicks.filter(k=>k.variante===s.wahl);if(s.wahl)w.push({bauteil:b.id,variante:s.wahl,param_sha:b.varianten.find(v=>v.id===s.wahl).param_sha,parameter:b.varianten.find(v=>v.id===s.wahl).parameter,klicks:kl,zeit:new Date().toISOString()});
 else w.push({bauteil:b.id,variante:null,grund:s.grund||'keine_wahl',klicks:[]})});
 return {format:'form_wahl_v1',seite_id:D.seite_id,kamera_bezug:D.kamera_bezug,varianten:D.bauteile.map(b=>({bauteil:b.id,varianten:b.varianten.map(v=>({id:v.id,param_sha:v.param_sha,parameter:v.parameter}))})),wahlen:w,verworfen_fotos:verw}}
document.getElementById('speichern').onclick=()=>{const j=JSON.stringify(export_(),null,1);document.getElementById('aus').value=j;const t=document.getElementById('aus'),m=document.getElementById('msg');t.focus();t.select();let ok=false;try{ok=document.execCommand('copy')}catch(e){}if(!ok&&navigator.clipboard){navigator.clipboard.writeText(j).then(()=>{m.textContent=' Text kopiert'},()=>{m.textContent=' Kopieren gesperrt: Text unten markieren und kopieren'});return}m.textContent=ok?' Text kopiert':' Kopieren gesperrt: Text unten markieren und kopieren'};
window.__export=export_;window.__waehle=(bid,vid,fi)=>{const b=D.bauteile.find(x=>x.id===bid);const s=S[bid]=S[bid]||{wahl:null,grund:null,klicks:[],verw:{}};waehle(b,s,vid,b.fotos[fi])};
zeichne();
</script></body></html>""".replace("__PW__", str(PANEL_PX))


# ---------------------------------------------------------------------------- Aufruf
def _lade(p): return json.load(open(p))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--kurzkette", required=True, help="Ordner modelle/<objekt> einer Kurzkette (objekt.json, audit/, messprotokoll/)")
    ap.add_argument("--bauteile", default="traufe,umgang,durchfahrt"); ap.add_argument("--seite", default="-n", help="Traufseite (-d,+d,-n,+n)"); ap.add_argument("--fid", default="f00")
    ap.add_argument("--stl", default=None); ap.add_argument("--n", type=int, default=3); ap.add_argument("--aus", required=True)
    try: sys.stdout.reconfigure(line_buffering=True)          # 15.12.2026: Job-Log war ueber 5 h leer (python -I puffert in Datei) - Fortschritt sofort sichtbar
    except Exception: pass
    import time as _t; t_start = _t.time()
    a = ap.parse_args(argv); od = os.path.abspath(a.kurzkette); au = os.path.join(od, "audit"); objekt = os.path.join(od, "objekt.json"); mp = os.path.join(od, "messprotokoll")
    import ecken_klickseite as KS
    stl = a.stl or KS.stl_finden(objekt); print(f"FORMSEITE Sichtpruefung: {'STL ' + str(stl) if stl else 'AUS'}"); bauteile = []; hinweise = []
    oe = _lade(os.path.join(au, "oeffnungen_auto.json")) if os.path.exists(os.path.join(au, "oeffnungen_auto.json")) else {}
    ri = ray_modell(modell_laden(stl)) if stl else None          # 15.12.2026: Modell auch fuer Belegfoto-Sicht + verdeckte Linien (gestrichelt)
    obj = _lade(objekt); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    for name in a.bauteile.split(","):
        print(f"FORMSEITE Fortschritt: Bauteil {name} beginnt ({_t.time() - t_start:.0f} s seit Start)"); t_b = _t.time()
        if name == "traufe": dp = _lade(os.path.join(au, "dach_profil.json")); V, P, h = varianten_traufe(dp, a.seite); stufe = (dp.get("traufe_foto") or {}).get("seiten", {}).get(a.seite); titel = f"G1 Traufkante Seite {a.seite}"; frage = "Wo endet das Dach? Welche Linie liegt auf der aeusseren unteren Kante der Dachtraufe (ueber der Wand)?"
        elif name == "umgang": stufe = _lade(os.path.join(au, "umgang_auto.json")); V, P, h = varianten_umgang(stufe, oe); titel = "G1 Umgang unter der Traufe"; frage = "Gibt es unter dem Dach einen offenen, dunklen Laufgang mit Pfosten - und wie viele Pfosten stehen je Seite?"
        elif name == "durchfahrt": V, P, h = varianten_durchfahrt(oe, a.fid); stufe = next((s.get("innen_foto") for s in (oe.get(a.fid) or {}).get("oeffnungen", []) if s.get("durchfahrt") and s.get("innen_foto")), None); titel = f"G2 Durchfahrt (Stirn {a.fid})"; frage = "Was liegt hinter dem Torbogen: Tonnengewoelbe oder flache Balkendecke, und springen die Innenwaende zurueck?" + (f" HINWEIS: {h}" if h else "")
        else: print("FORMSEITE unbekanntes Bauteil", name); return 2
        if len(V) < MIN_VARIANTEN: print(f"FORMSEITE {name}: {len(V)} belegte Kandidaten (< {MIN_VARIANTEN}) - KEINE Auswahl angeboten. {h}"); hinweise.append(dict(bauteil=name, varianten=len(V), grund=h)); continue
        # 15.12.2026 (P-D): ZUERST die Fotos, die die Stufe selbst als Beleg nutzt (Durchfahrt: Blick hinein), dann Sicht auf die Linien; reicht das nicht, Rueckfall Punkt-Fotowahl
        bn, bq = belegnamen(name, stufe); print(f"FORMSEITE {name}: Belegfotos der Stufe {len(bn)} ({bq})"); fl, zeilen = [], []
        if bn:
            bf, fehlt = [], []
            for nm in bn:
                try: bf.extend(KS.fotos_aus_namen(mp, fd, [nm]))
                except (FileNotFoundError, OSError, KeyError, ValueError): fehlt.append(nm)
            if fehlt: print(f"FORMSEITE {name}: {len(fehlt)} Belegfotos ohne K-Datei/Foto: {', '.join(fehlt[:6])}")
            fl, bi = belegfotos_waehlen(bf, V, a.n, ri); zeilen.append(bi["zeile"] + (f", ohne K-Datei/Foto {len(fehlt)}" if fehlt else ""))
        if len(fl) < a.n:
            fe, info = KS.sichtfotos_je_ecke(objekt, P, a.n, stl, mp, None); da = {f["name"] for f in fl}; fl += [dict(f, weitere=True) if fl else f for f in fe if f["name"] not in da]; zeilen.append(info.get("filter_zeile", ""))
        print(f"FORMSEITE {name}: {len(V)} Varianten, {len(fl)} Fotos nach Filtern")
        t_s = _t.time() - t_b; t_b = _t.time(); b = bauteil_daten(name, titel, frage, V, P, fl, ri=ri); print(f"FORMSEITE Zeit {name}: Fotowahl {t_s:.1f} s, Bilder {_t.time() - t_b:.1f} s ({len(fl)} Fotos)"); print(f"FORMSEITE {name}: {len(b['fotos'])} Fotos mit Linien im Bild"); b["filter_zeile"] = " | ".join(z for z in zeilen if z)
        if not b["fotos"]: print(f"FORMSEITE {name}: KEIN Foto mit Lagebeleg/Sicht - keine Seite fuer dieses Bauteil"); hinweise.append(dict(bauteil=name, varianten=len(V), grund="kein Foto")); continue
        bauteile.append(b)
    if not bauteile: print("FORMSEITE FEHLER: kein Bauteil mit Varianten + Fotos"); return 3
    r = seite_bauen(bauteile, a.aus, os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(od)))) , hinweise)
    print(f"FORMSEITE {len(bauteile)} Bauteil(e) -> {a.aus} ({r['bytes'] / 1024:.0f} kB, Seite {r['seite_id']}), gesamt {_t.time() - t_start:.0f} s"); return 0


if __name__ == "__main__":
    sys.exit(main())
