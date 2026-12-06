#!/usr/bin/env python3
"""bauart_kanten.py - ERWARTETE KANTEN JE BAUSTEIN ("Kantenwahl aus der Bauart", Methodenwechsel Nutzer 03.12.2026 22:00, Schritt 2).
Synonyme: Bauart-Kantenliste, Kantenwahl, erwartete Kante, Soll-Kante, Doppelkante, Rahmen/Laibung, Ringkante, Nachbarkante, Kantenzuordnung.

WARUM: V3 war gut, weil der Agent beim Punktepicken wusste, WELCHE Kante zu welchem Bauteil gehoert. Die Kette nahm "die staerkste Kante in der Naehe"
und verwarf echte Doppelkanten (Rahmen + Laibung eines Rundbogenfensters, Ringe einer Uhr) als Streifen/Fugen; im grob-Pfad nahm sie die Kante der
naechsten Ortstein-Lage. Hier nennt jeder Baustein seine Kanten - generisch aus SEINER Geometrie (denselben Masslisten, die der Generator liest), keine
Objekt-/Zonen-Sonderfaelle. Gestalt kommt NICHT daraus (OBERSTE REGEL): die Liste sagt nur, wo die Messung eine Kante erwarten darf und zu welchem Teil sie gehoert.

KANTE = dict(id, teil, bauart, art, fassade, punkte (N, 3) Weltmeter im STL-Rahmen (STL-Einheit x stl_massstab/1000, wie konvergenz.teile_schreiben),
            uzw (N, 3) Fassadenkoordinaten, doppel [(partner_id, abstand_m)]).
ART: 'umriss' (Aussenkante des Teils gegen die Wand), 'rahmen' (Vorderkante einer Oeffnung/Gewaende), 'laibung' (Hinterkante der Oeffnung, Tiefe),
     'ring' (konzentrische Ringkante, Uhr), 'fuge' (erlaubte Fuge/Lagerkante zwischen Steinen derselben Bauart - keine Teilkante, aber kein Streifen).
DOPPELKANTE: zwei Kanten desselben Bausteins, parallel, mit Abstand (Rahmen/Laibung: Tiefe; Gewaende aussen/innen: Breite; Ringe: Radiendifferenz;
             Band oben/unten: Hoehe). Eine erwartete Doppelkante ist KEIN Streifen (kante_signiert.messen erwartet=...).

SCHNITTSTELLE (auch fuer Schritt 3 "Suche vom Foto aus"):
  kanten_objekt(audit_dir, objekt=None) -> Liste aller erwarteten Kanten des Objekts (alle Bausteine aus audit/*_auto.json).
  kanten_zone(kanten, teil_punkte) -> (eigen_ids, fremd_ids): eigen = Kanten mit Punkten in der u/z-Ausdehnung des Teils (Zonen-STL in Weltmetern).
  wandbezug(kanten, kam, md, versatz) -> {baustein: w der gebauten Wand} aus der Modelltiefe (Generator setzt Bausteine an die gebaute Wand).
  projizieren(punkte, R, t, f, cx, cy, tr) -> (N, 2) Pixel (gleiche Kamera wie render_kern/teil_fotoform: x = R (X + tr) + t).
  kantenkarte(kanten, kam, shape, versatz, eigen_ids, md=None) -> dict(karte int32 (-1 = keine), eigen bool[id], art[id], doppel) fuer kante_signiert.messen
    (mit md: Wandbezug + nur sichtbare Kantenpunkte).
Masslisten-Formate (Generator tools/bauteile.py): fenster_auto (fenster_aus_json: Oeffnung u0..z1 + bogen + tiefe, nische, sohlbank),
  oeffnungen_auto (oeffnungen_aus_wandbild: form/u/breite/kaempfer/scheitel, aussenmass, gewaende, wand_tiefe_m), uhren_auto (uhren_aus_json: vektor ra/ri/band/
  ziffer bzw. d_aussen/d_innen), linien_auto (bauteile: band/gesims u0..z1 + profil), ortsteine_auto (Lagen je Fassadenecke: u_kante/u_stein/z0/z1/lagen/lang/kurz).
Test: tools/test_bauart_kanten.py (synthetisch). Konstanten: tools/schwellen_register.json (BOGEN_SEG, KANTE_RAND_M, WAND_W_MAX, KANTE_REF_M, WAND_REF_MIN, WAND_SCHRITTE, SICHT_TOL_M, SICHT_REL, EBENE_MIN_M).
Verwandt: tools/kante_signiert.py (Messung je erwarteter Kante, Streifen-/Nachbarregel), tools/teil_fotoform.py (RCPARK_BAUART_KANTEN), tools/rueckrechnung_kette.py.
"""
import os, sys, json, math
import numpy as np

BOGEN_SEG = 24        # Stuetzpunkte je Bogen (Zeichnen im Foto: < 1 px Sehnenfehler bis 2 m Radius bei 200 px/m)
KANTE_RAND_M = 0.1    # Teilkasten-Rand fuer 'eigen' (wie neben_details.auswahl: Dreiecke, die den Kasten um 0,1 m ueberlappen, gehoeren zum Teil)
PUNKT_ABSTAND_M = 0.05  # Punktdichte der Kantenzuege (Zeichnen als Polylinie, Teilkasten-Test je Punkt)
WAND_W_MAX = 2.0      # Teil gehoert zu einer Fassade, wenn es im Median <= 2 m vor/hinter ihrer Masslisten-Ebene liegt (Gegenseite: Gebaeudetiefe >> 2 m)
KANTE_REF_M = 0.15    # Wandbezug: Referenzpunkte 0,15 m ausserhalb der Bausteinkanten (auf der Wand neben dem Baustein, ~2 x Druckmindestmass)
WAND_REF_MIN = 5      # mindestens so viele Referenzpunkte mit Modellflaeche, sonst kein Wandbezug (Masslisten-Ebene)
WAND_SCHRITTE = 3     # Iterationen Sehstrahl -> Flaeche (schiefer Blick: der Strahl trifft die Wand nicht genau bei (u, z))
SICHT_TOL_M = 0.15    # Kantenpunkt sichtbar, wenn hoechstens 0,15 m (bzw. SICHT_REL der Tiefe) hinter der sichtbaren Modellflaeche (Kante liegt AUF einer Flaechengrenze)
SICHT_REL = 0.002     # ... relativ wie kante_signiert.TIEFE_REL (0,2 % der Tiefe: 47 m -> 9 cm)
EBENE_MIN_M = 0.02    # zweite Ebene einer Stufenkante erst ab 2 cm Hoehenunterschied (wie kante_signiert.TIEFE_ABS: Relief-Ziffern 1-2 cm)


# ---------------------------------------------------------------- Formen in der Fassadenebene (u, z)
def _dicht(P, schritt=PUNKT_ABSTAND_M):
    """Polylinie (N, 2) auf Punktabstand <= schritt verdichten (Kasten-Test je Punkt, Zeichnen)."""
    P = np.asarray(P, float)
    if len(P) < 2: return P
    out = [P[:1]]
    for a, b in zip(P[:-1], P[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / schritt)))
        out.append(a + (b - a) * (np.arange(1, k + 1) / k)[:, None])
    return np.vstack(out)


def bogen_linie(u0, u1, kaempfer, scheitel, form="rund", n=BOGEN_SEG):
    """Bogen von (u0, kaempfer) ueber den Scheitel nach (u1, kaempfer) -> (N, 2). form: rund (Halbellipse), stich/segment (Kreisbogen durch drei Punkte),
    spitz (zwei Kreisboegen mit senkrechter Tangente am Kaempfer), korb (Halbellipse), gerade (Sturz waagerecht auf Scheitelhoehe)."""
    c, a, h = 0.5 * (u0 + u1), 0.5 * (u1 - u0), float(scheitel) - float(kaempfer)
    if form in ("gerade", None) or h <= 1e-6 or a <= 1e-6:
        return np.array([[u0, kaempfer], [u0, max(kaempfer, scheitel)], [u1, max(kaempfer, scheitel)], [u1, kaempfer]], float)
    if form == "spitz":
        R = (a * a + h * h) / (2 * a)                                            # Kreis um (u0 + R, k) durch (u0, k) und (c, s)
        p_end = math.atan2(h, c - (u0 + R)); w = np.linspace(math.pi, p_end, n // 2 + 1)
        L = np.stack([u0 + R + R * np.cos(w), kaempfer + R * np.sin(w)], 1)
        Rr = np.stack([2 * c - L[::-1, 0], L[::-1, 1]], 1)
        return np.vstack([L, Rr[1:]])
    if form in ("stich", "segment"):
        R = (a * a + h * h) / (2 * h); zc = float(scheitel) - R; p0 = math.atan2(kaempfer - zc, -a); w = np.linspace(p0, math.pi - p0, n + 1)
        return np.stack([c - R * np.cos(w), zc + R * np.sin(w)], 1)
    w = np.linspace(math.pi, 0.0, n + 1)                                          # rund / korb / sonst: Halbellipse
    return np.stack([c + a * np.cos(w), kaempfer + h * np.sin(w)], 1)


def umriss_oeffnung(u0, u1, z0, z1, bogen=None, unten=True):
    """Geschlossener Umriss einer Oeffnung/Nische (links hoch, Bogen bzw. Sturz, rechts runter, Sohle) -> (N, 2)."""
    b = bogen or {}
    k, s = float(b.get("kaempfer", z1)), float(b.get("scheitel", z1))
    form = b.get("form", "gerade") if b else "gerade"
    top = bogen_linie(u0, u1, min(k, s), max(k, s), form) if form != "gerade" else np.array([[u0, z1], [u1, z1]], float)
    P = np.vstack([[[u0, z0]], top, [[u1, z0]]] + ([[[u0, z0]]] if unten else []))
    return _dicht(P)


def kreis(u, z, r, n=4 * BOGEN_SEG):
    w = np.linspace(0, 2 * math.pi, n + 1)
    return _dicht(np.stack([u + r * np.cos(w), z + r * np.sin(w)], 1))


def rechteck(u0, u1, z0, z1):
    return _dicht(np.array([[u0, z0], [u0, z1], [u1, z1], [u1, z0], [u0, z0]], float))


# ---------------------------------------------------------------- Bausteine -> Kanten (Fassadenkoordinaten)
class _Liste:
    def __init__(self, fid, F):
        self.fid = fid; self.o = np.asarray(F["o"], float)[:2]; self.d = np.asarray(F["d"], float)[:2]; self.n = np.asarray(F["n"], float)[:2]; self.k = []

    def neu(self, teil, bauart, art, uz, w):
        uz = np.asarray(uz, float); w_ = np.broadcast_to(np.asarray(w, float), (len(uz),))
        uzw = np.stack([uz[:, 0], uz[:, 1], w_], 1)
        xy = self.o[None] + uzw[:, :1] * self.d[None] + uzw[:, 2:3] * self.n[None]
        self.k.append(dict(teil=teil, baustein="/".join(teil.split("/")[:3]), bauart=bauart, art=art, fassade=self.fid, uzw=uzw, rahmen=(self.o, self.d, self.n),
                           punkte=np.stack([xy[:, 0], xy[:, 1], uzw[:, 1]], 1), doppel=[]))
        return len(self.k) - 1

    def paar(self, i, j, abstand):
        self.k[i]["doppel"].append((j, round(float(abstand), 4))); self.k[j]["doppel"].append((i, round(float(abstand), 4)))


def _j(x):
    return json.loads(x) if isinstance(x, str) else x


def fenster_kanten(L, f, i):
    """Rundbogenfenster mit Nische (bauteile.fenster_aus_json): Nischenumriss (Wand -> Nische), Oeffnung vorn (rahmen, Tiefe der Nische) und hinten
    (laibung, Nische + Laibungstiefe) = Doppelkante mit Abstand Laibungstiefe; Sohlbank als Kasten vor der Wand."""
    t = f"fenster/{L.fid}/{i}"; N = f.get("nische") or None; tn = float(N.get("tiefe") or 0.0) if N else 0.0; tf = float(f.get("tiefe") or 0.0)
    if N: L.neu(t + "/nische", "fenster", "umriss", umriss_oeffnung(N["u0"], N["u1"], N["z0"], N["z1"], N.get("bogen")), 0.0)
    z0 = max(float(f["z0"]), float(N["z0"])) if N else float(f["z0"])
    U = umriss_oeffnung(f["u0"], f["u1"], z0, f["z1"], f.get("bogen"))
    a = L.neu(t + "/oeffnung", "fenster", "rahmen", U, -tn)
    if tf > 0: L.paar(a, L.neu(t + "/oeffnung", "fenster", "laibung", U, -(tn + tf)), tf)
    S = f.get("sohlbank")
    if S and all(k in S for k in ("u0", "u1", "z0", "z1")):
        L.neu(t + "/sohlbank", "fenster", "umriss", rechteck(S["u0"], S["u1"], S["z0"], S["z1"]), float(S.get("auskragung") or 0.0))
    portal_kanten(L, f, t, z0)


def portal_kanten(L, f, t, z0):
    """04.12.2026 TOR55 Baustein 'Portal mit Profil' (tools/portal_profil.py, bauteile.portal_profil_schnitt): je Profilstufe ein Rechteck (offen unten, Schwelle) in
    ihrer gemessenen Tiefe w - Fasenkante (Vorderseite) und Lochkante (lichte Oeffnung) = Doppelkante mit Abstand Fasentiefe; Gewaende-Aussenkante (Umriss) vorn."""
    P = ((f.get("gewaende") or {}).get("profil") or {}); S = P.get("stufen") or []
    if len(S) != 2: return
    G = f["gewaende"]; vs = (G.get("vorderseite") or {}).get("w")
    if len(G.get("umriss") or []) >= 3 and vs is not None:
        um = np.array([list(map(float, p)) for p in G["umriss"]], float); L.neu(t + "/portal/aussen", "portal_profil", "umriss", _dicht(np.vstack([um, um[:1]])), float(vs))
    ix = [L.neu(t + f"/portal/{s['rolle']}", "portal_profil", "rahmen" if s["rolle"] == "fase" else "laibung",
                umriss_oeffnung(s["u0"], s["u1"], z0, s["z1"], unten=False), float(s["w"])) for s in S]
    L.paar(ix[0], ix[1], abs(float(S[0]["w"]) - float(S[1]["w"])))


def oeffnung_kanten(L, o, i):
    """Tor/Durchfahrt (bauteile.oeffnungen_aus_wandbild): lichte Weite (rahmen = Innenkante) + Laibung (Tiefe wand_tiefe_m bzw. tiefe_m, gekappt auf
    die Wandstaerke ist unbekannt -> nur, wenn die Oeffnung KEINE Durchfahrt ist), Aussenmass/Gewaende (umriss, Doppelkante mit Abstand Gewaendebreite)."""
    t = f"oeffnung/{L.fid}/{i}"
    if not all(k in o for k in ("u", "breite", "kaempfer", "scheitel")): return
    u0, u1 = o["u"] - 0.5 * o["breite"], o["u"] + 0.5 * o["breite"]; z0 = float(o.get("unten", 0.0) or 0.0)
    a = L.neu(t, "oeffnung", "rahmen", umriss_oeffnung(u0, u1, z0, o["scheitel"], dict(form=o.get("form", "rund"), kaempfer=o["kaempfer"], scheitel=o["scheitel"]), unten=False), 0.0)
    A = _j(o.get("aussenmass"))
    if isinstance(A, dict) and all(k in A for k in ("breite", "kaempfer", "scheitel")):
        v0, v1 = o["u"] - 0.5 * A["breite"], o["u"] + 0.5 * A["breite"]
        b = L.neu(t + "/gewaende", "oeffnung", "umriss", umriss_oeffnung(v0, v1, z0, A["scheitel"], dict(form=o.get("form", "rund"), kaempfer=A["kaempfer"], scheitel=A["scheitel"]), unten=False), 0.0)
        L.paar(a, b, 0.5 * (A["breite"] - o["breite"]))


def uhr_kanten(L, U, i):
    """Uhr (bauteile.uhren_aus_json): Aussenring (umriss, r_a), Ringband-Kanten (ring), Innenfeld (ring, r_i); Ziffernband innen/aussen als 'fuge' (Ziffern-
    kanten sind erwartet, aber keine Teilkante). Mit Vektor-Massen (uhren_wandbild.vektor_mass) deren Radien, sonst d_aussen/d_innen. Konzentrische Ringe =
    Doppelkanten mit der Radiendifferenz als Abstand."""
    t = f"uhr/{L.fid}/{i}"; V = U.get("vektor") or {}
    if not (V.get("ra") or U.get("d_aussen")): return
    ra = float(V.get("ra") or 0.5 * float(U["d_aussen"]))
    ri = float(V["ri"]) if V.get("ri") else (0.5 * float(U["d_innen"]) if U.get("d_innen") else None)   # ohne Mass kein Innenring (kein Handwert)
    radien = [(ra, "umriss")]
    B = V.get("band") or {}
    for r_ in (B.get("r_g1"), B.get("r_g0")):
        if r_ and (ri or 0.0) < float(r_) < ra + KANTE_RAND_M and all(abs(float(r_) - r) > EBENE_MIN_M for r, _ in radien): radien.append((float(r_), "ring"))
    if ri and all(abs(ri - r) > EBENE_MIN_M for r, _ in radien): radien.append((ri, "ring"))
    Z = V.get("ziffer") or {}
    for r_ in (Z.get("r0"), Z.get("r1")):
        if r_ and all(abs(float(r_) - r) > EBENE_MIN_M for r, _ in radien): radien.append((float(r_), "fuge"))
    ids = [L.neu(t, "uhr", art, kreis(U["u"], U["z"], r), 0.0) for r, art in radien]
    for a in range(len(ids)):
        for b in range(a + 1, len(ids)): L.paar(ids[a], ids[b], abs(radien[a][0] - radien[b][0]))


def linien_kanten(L, B, i):
    """Band/Gesims (linien_auto 'bauteile'): Unterkante + Oberkante (umriss) = Doppelkante mit Abstand Bandhoehe; Profilknicke (profil [z, w]) als 'fuge'."""
    if not all(k in B for k in ("u0", "u1", "z0", "z1")): return
    t = f"band/{L.fid}/{i}"; w = float(B.get("ausladung") or 0.0)
    a = L.neu(t, B.get("art") or "band", "umriss", _dicht([[B["u0"], B["z0"]], [B["u1"], B["z0"]]]), w)
    b = L.neu(t, B.get("art") or "band", "umriss", _dicht([[B["u0"], B["z1"]], [B["u1"], B["z1"]]]), w)
    L.paar(a, b, float(B["z1"]) - float(B["z0"]))
    for zp, wp in (B.get("profil") or [])[1:-1]:
        if float(B["z0"]) + 0.01 < float(zp) < float(B["z1"]) - 0.01: L.neu(t, B.get("art") or "band", "fuge", _dicht([[B["u0"], zp], [B["u1"], zp]]), float(wp))


def ortstein_kanten(L, K, i):
    """Ortsteine/Eckquader (ortsteine_auto 'kanten' je Fassadenecke): Lagen gleicher Hoehe zwischen z0 und z1 (lagen Stueck), abwechselnd lang/kurz von der
    Kante u_kante in Richtung 'richtung'. Je Lage ein Stein (umriss) als eigenes Teil (Nachbarlage = fremd), Lagerfugen = Ober-/Unterkante der Steine."""
    if not all(k in K for k in ("u_kante", "z0", "z1", "lagen", "lang_m")) or int(K["lagen"]) < 1: return   # ohne Steinlaenge keine Kanten (kein Handwert)
    n = int(K["lagen"]); z = np.linspace(float(K["z0"]), float(K["z1"]), n + 1); s = float(K.get("richtung") or 1.0)
    lang = float(K["lang_m"]); kurz = float(K.get("kurz_m") or lang); w = float(K.get("vorsprung_m") or 0.0)
    for j in range(n):
        b = lang if j % 2 == 0 else kurz; u0 = float(K.get("u_stein", K["u_kante"])); u1 = u0 + s * b   # Breite ab Fotokante u_stein (so misst ortsteine.py; 06.12. KET101)
        L.neu(f"ortstein/{L.fid}/{i}/{j}", "ortstein", "umriss", rechteck(min(u0, u1), max(u0, u1), z[j], z[j + 1]), w)


def vorbau_kanten(L, G, i):
    """Vorbau/Galerie-Gruppe (vorbauten_auto 'gruppen', Generator bauteile Vorbau aus kanten_mass): Vorderkanten des Vorbaus als Rechteck u0..u1 x z0..z1
    auf der Tiefe der Ausladung (kanten_mass.ausladung) - die Wandanschlusskante liegt frontal auf demselben u und ist keine eigene Zuordnung."""
    if not all(k in G for k in ("u0", "u1", "z0", "z1")): return
    KM = _j(G.get("kanten_mass")) or {}
    v = KM.get("ausladung") if isinstance(KM, dict) else None
    if v is None: v = G.get("ausladung")
    if not isinstance(v, (int, float)): return                                                       # ohne gemessene Ausladung keine Vorderkante (kein Handwert)
    L.neu(f"vorbau/{L.fid}/{i}", "vorbau", "umriss", rechteck(G["u0"], G["u1"], G["z0"], G["z1"]), float(v))


# Masslisten-Feld (relativ zum Element 'fid/feld/i') -> welche erwartete Kante es misst: (Teil-Endung, Kantenart, Groesse). Groesse: links/rechts/unten/oben
# (Lage einer Kante; 'oben' eines Bogens = Bogenscheitel, Grundform 'bogen'), abstand (links-rechts), mitte, durchmesser/radius (Kreis), mitte_u/mitte_z
# (Kreismitte), tiefe (w der Kante gegen die Masslisten-Ebene). Eine Entscheidung = eine Funktion (Doku/projekt/pipeline.md Gilt): foto_suche und jede
# andere Stufe holen "welche Kante misst dieses Mass" nur hier. Felder mit GLEICHEM Ziel (Teil, Art, Groesse; Kreis: Radius/Durchmesser) sind EIN Mass
# (z. B. Fenster z1 und bogen/scheitel = Bogenscheitel; Uhr d_aussen = 2 x vektor/ra): foto_suche.uebernehmen schreibt das andere Feld abgeleitet mit.
# VOLLSTAENDIG (04.12.2026, Auftrag "MASS_ZIEL vollstaendig"): jedes Feld, das ein Kantenbaustein unten liest, steht hier oder in MASS_AUSNAHMEN mit Grund
# (Waechter tools/test_mass_ziel_vollstaendig.py liest die Felder per Aufzeichnung aus den Kantenfunktionen).
MASS_ZIEL = {
    ("fenster", "u0"): ("/oeffnung", "rahmen", "links"), ("fenster", "u1"): ("/oeffnung", "rahmen", "rechts"), ("fenster", "z0"): ("/oeffnung", "rahmen", "unten"),
    ("fenster", "z1"): ("/oeffnung", "rahmen", "oben"), ("fenster", "bogen/scheitel"): ("/oeffnung", "rahmen", "oben"),
    ("fenster", "nische/u0"): ("/nische", "umriss", "links"), ("fenster", "nische/u1"): ("/nische", "umriss", "rechts"),
    ("fenster", "nische/z0"): ("/nische", "umriss", "unten"), ("fenster", "nische/z1"): ("/nische", "umriss", "oben"),
    ("fenster", "nische/bogen/scheitel"): ("/nische", "umriss", "oben"),
    ("oeffnung", "breite"): ("", "rahmen", "abstand"), ("oeffnung", "u"): ("", "rahmen", "mitte"), ("oeffnung", "scheitel"): ("", "rahmen", "oben"),
    ("oeffnung", "aussenmass/breite"): ("/gewaende", "umriss", "abstand"), ("oeffnung", "aussenmass/scheitel"): ("/gewaende", "umriss", "oben"),
    ("uhr", "d_aussen"): ("", "umriss", "durchmesser"), ("uhr", "vektor/ra"): ("", "umriss", "radius"),
    ("uhr", "u"): ("", "umriss", "mitte_u"), ("uhr", "z"): ("", "umriss", "mitte_z"),
    ("band", "z0"): ("", "umriss", "unten"), ("band", "z1"): ("", "umriss", "oben"), ("band", "ausladung"): ("", "umriss", "tiefe"),
    ("vorbau", "kanten_mass/ausladung"): ("", "umriss", "tiefe"), ("vorbau", "ausladung"): ("", "umriss", "tiefe"),
    ("vorbau", "u0"): ("", "umriss", "links"), ("vorbau", "u1"): ("", "umriss", "rechts"), ("vorbau", "z0"): ("", "umriss", "unten"), ("vorbau", "z1"): ("", "umriss", "oben"),
}
# Felder, die ein Kantenbaustein liest, die aber KEIN Kantenmass der Suche vom Foto aus sind - je mit Grund (nie still fehlen).
_KAEMPFER = "Kaempfer: tangentialer Uebergang Pfosten -> Bogen, keine Kante im Foto; bestimmt nur die Bogenhoehe (Form) zwischen gemessenem Scheitel und Seiten"
_FORM = "Formklasse (rund/stich/spitz/gerade), kein Mass - Formfamilie am Foto (oeffnung_bauart / loch_gewaende)"
_LAIBUNG = ("Tiefe hinter der Vorderkante (Laibung/Nischengrund): Hinterkante im Frontalfoto verdeckt oder so dunkel wie das Loch - eigenes Werkzeug "
            "Laibung aus Schraegfotos (tools/laibung_aus_fotos.py, Doku/projekt/wolke-wandbild/oeffnungen.md 29.11.)")
_RING = ("konzentrische 'ring'-Kante der Uhr: mehrere Ringe gleicher Art im Baustein, (Teil, Art, Groesse) unterscheidet sie nicht - Ziel waere nur ueber den "
         "Radiuswert eindeutig; Masse aus tools/uhren_wandbild.vektor_mass (Ringbaender je Foto); offen")
MASS_AUSNAHMEN = {
    ("fenster", "bogen/kaempfer"): _KAEMPFER, ("fenster", "nische/bogen/kaempfer"): _KAEMPFER,
    ("fenster", "bogen/form"): _FORM, ("fenster", "nische/bogen/form"): _FORM,
    ("fenster", "tiefe"): _LAIBUNG, ("fenster", "nische/tiefe"): _LAIBUNG,
    ("fenster", "sohlbank/u0"): "Sohlbank: eigener Baustein mit eigener Fotomessung (tools/sohlbank_aus_fotos.py, eigener Beleg + gestalt_quelle im Generator)",
    ("fenster", "sohlbank/u1"): "Sohlbank: eigener Baustein (sohlbank_aus_fotos)", ("fenster", "sohlbank/z0"): "Sohlbank: eigener Baustein (sohlbank_aus_fotos)",
    ("fenster", "sohlbank/z1"): "Sohlbank: eigener Baustein (sohlbank_aus_fotos)", ("fenster", "sohlbank/auskragung"): "Sohlbank: eigener Baustein (sohlbank_aus_fotos, Auskragung)",
    ("oeffnung", "kaempfer"): _KAEMPFER, ("oeffnung", "aussenmass/kaempfer"): _KAEMPFER, ("oeffnung", "form"): _FORM,
    ("oeffnung", "unten"): "Durchfahrt/Tor: Unterkante = Strasse/Boden, der Umriss hat keine Sohle (umriss_oeffnung unten=False) - keine Kante",
    ("uhr", "vektor/ri"): _RING, ("uhr", "d_innen"): _RING, ("uhr", "vektor/band/r_g0"): _RING, ("uhr", "vektor/band/r_g1"): _RING,
    ("uhr", "vektor/ziffer/r0"): "Ziffernband: Ziffernkanten sind erwartet ('fuge' des Bausteins), aber keine Teilkante - nie Ziel (formklasse)",
    ("uhr", "vektor/ziffer/r1"): "Ziffernband: Ziffernkanten sind erwartet ('fuge' des Bausteins), aber keine Teilkante - nie Ziel (formklasse)",
    ("band", "u0"): "Bandende: das Band laeuft bis an Ecke/Nachbarteil, der Baustein zeichnet nur Ober-/Unterkante (keine Endkante)",
    ("band", "u1"): "Bandende: das Band laeuft bis an Ecke/Nachbarteil, der Baustein zeichnet nur Ober-/Unterkante (keine Endkante)",
    ("band", "profil"): "Profilknicke: Musterkanten ('fuge'), Lage aus dem Profilschnitt (Kanten-Tiefen-Sweep der Flaeche), kein Einzelkantenmass",
    ("band", "art"): "Bauart-Name (band/gesims), kein Mass",
}
# Bauarten, die die Suche vom Foto aus nicht misst (ganz, mit Grund)
BAUART_AUSNAHMEN = {
    "ortstein": "Ortsteine: Lagenteilung (lagen, lang/kurz, richtung) ist Stueckzahl + Muster - zaehlt tools/ortsteine (Foto), jede Lage ist ein eigenes Teil "
                "ohne eigenes Massfeld; foto_suche misst keine Ortsteine",
}
GRUNDFORM_MIN_M = 0.3    # gerade Teilstuecke einer Kante erst ab 0,3 m als eigene Grundform (Konsens ueber >= 30 Zeilen bei 1 cm Raster; Sohlbank-Seiten 0,1 m nicht)
BOGEN_NEIGUNG_GRAD = 30.0  # Bogenscheitel: Teil des Bogens mit Steigung <= 30 Grad (nahe waagerecht; Kantenpixel quer zur Steigung, Radiusfehler 20 % -> < 3 cm am Rand)


def _bogen_scheitel(uz, min_m=GRUNDFORM_MIN_M, neigung=BOGEN_NEIGUNG_GRAD):
    """Bogenstueck (Punkte (N, 2), weder senkrecht noch waagerecht) -> Grundform 'bogen' um den SCHEITEL (hoechster Punkt, waagerechte Tangente) oder None.
    Bereich = zusammenhaengender Teil um den Scheitel mit Steigung <= neigung (Kurvenkante, nicht die Pfosten); profil = [(du, dz)] relativ zum Scheitel
    (dz <= 0), lage = Scheitelhoehe. Spitzbogen mit steilem Scheitel (Ecke) -> None (Scheitel ist dort eine Ecke, keine Kurvenkante)."""
    P = _dicht(uz, 0.5 * PUNKT_ABSTAND_M)
    if len(P) < 5: return None
    i0 = int(np.argmax(P[:, 1])); t = math.tan(math.radians(neigung))
    if i0 in (0, len(P) - 1): return None
    def steil(i, j):
        d = P[j] - P[i]; return abs(d[0]) < 1e-9 or abs(d[1]) > t * abs(d[0]) + 1e-9
    a = i0
    while a > 0 and not steil(a - 1, a): a -= 1
    b = i0
    while b < len(P) - 1 and not steil(b, b + 1): b += 1
    Q = P[a:b + 1]
    if Q[:, 0].max() - Q[:, 0].min() < min_m or steil(i0 - 1, i0) or steil(i0, i0 + 1): return None
    us = float(P[i0, 0]); zs = float(P[i0, 1])
    return dict(form="bogen", lage=zs, bereich=[float(Q[:, 0].min()), float(Q[:, 0].max())], scheitel_u=us,
                profil=[[round(float(u - us), 4), round(float(z - zs), 4)] for u, z in Q])


def grundformen(k, min_m=GRUNDFORM_MIN_M):
    """Kantenzug (uzw) -> Grundformen fuer die Suche vom Foto aus: dict(form 'senkrecht' (lage u, bereich [z0, z1]) | 'waagerecht' (lage z, bereich [u0, u1])
    | 'kreis' (lage [u, z, r]) | 'bogen' (lage z des Scheitels, bereich [u0, u1], scheitel_u, profil [(du, dz)]), w). Kreis = geschlossener Zug mit gleichem
    Abstand zum Schwerpunkt; sonst gerade senkrechte/waagerechte Laeufe >= min_m und je Bogenstueck sein Scheitelbereich (_bogen_scheitel, 04.12.2026:
    vorher lieferten Boegen keine Grundform -> nische/z1 'kein Mass')."""
    P = k["uzw"]; w = float(np.median(P[:, 2])); uz = P[:, :2]
    if len(uz) > 8 and np.linalg.norm(uz[0] - uz[-1]) < 1e-6:
        c = uz[:-1].mean(0); r = np.linalg.norm(uz[:-1] - c, axis=1)
        if r.mean() > 0 and r.std() / r.mean() < 1e-3: return [dict(form="kreis", lage=[float(c[0]), float(c[1]), float(r.mean())], w=w)]
    out, lauf, krumm = [], None, []
    for a, b in zip(uz[:-1], uz[1:]):
        d = b - a
        t = "senkrecht" if abs(d[0]) < 1e-6 and abs(d[1]) > 0 else ("waagerecht" if abs(d[1]) < 1e-6 and abs(d[0]) > 0 else None)
        if t is None and np.linalg.norm(d) > 0:                                  # Bogenstueck sammeln (zusammenhaengend)
            if krumm and np.linalg.norm(krumm[-1][-1] - a) < 1e-9: krumm[-1].append(b)
            else: krumm.append([a, b])
        if lauf and t == lauf[0] and abs((a[0] if t == "senkrecht" else a[1]) - lauf[1]) < 1e-6: lauf[3] = b; continue
        if lauf: out.append(lauf)
        lauf = [t, (a[0] if t == "senkrecht" else a[1]), a, b] if t else None
    if lauf: out.append(lauf)
    g = []
    for t, x, a, b in out:
        i = 1 if t == "senkrecht" else 0; lo, hi = sorted((float(a[i]), float(b[i])))
        if hi - lo >= min_m: g.append(dict(form=t, lage=float(x), bereich=[lo, hi], w=w))
    for K in krumm:
        s = _bogen_scheitel(np.asarray(K, float), min_m)
        if s: g.append(dict(s, w=w))
    return g


SEITE_UZ = {"links": (-1.0, 0.0), "rechts": (1.0, 0.0), "unten": (0.0, -1.0), "oben": (0.0, 1.0)}


def blick_aussen(kantenart, w, seite):
    """Bevorzugte Blickrichtung auf eine Zielkante (04.12.2026, Fotowahl je Zielkante) in Fassadenkoordinaten (u, z, w), Einheitsvektor von der Kante zur
    Kamera. Eine Kante mit TIEFENSTUFE ist die Ecke zwischen Vorderflaeche (Normale +w) und Seitenflaeche; die Seitenflaeche schaut bei einem
    VORSTEHENDEN Teil (w > EBENE_MIN_M: Vorbau, Band) von der Mitte weg, bei einem VERTIEFTEN (Rahmen/Laibung einer Oeffnung, w < -EBENE_MIN_M) zur Mitte.
    Blick = Winkelhalbierende aus Vorder- und Seitennormale ("von aussen auf genau diese Kante": die Ecke und beide Flaechen sichtbar, Tiefe trianguliert).
    Ohne Tiefenstufe/Seite (Kreis, Kante in der Wandebene): frontal (0, 0, 1)."""
    s = SEITE_UZ.get(seite)
    if s is None: return (0.0, 0.0, 1.0)
    if kantenart in ("rahmen", "laibung") or w < -EBENE_MIN_M: v = -1.0
    elif w > EBENE_MIN_M: v = 1.0
    else: return (0.0, 0.0, 1.0)
    b = np.array([v * s[0], v * s[1], 1.0]); b /= np.linalg.norm(b)
    return tuple(round(float(x), 6) for x in b)


def mass_ziel(kanten, datei, pfad):
    """Massliste-Parameter (datei 'audit/x_auto.json', pfad 'f00/oeffnungen/0/breite') -> dict(element, bauart, ziel_teil, ziel_art, groesse, kanten [alle
    Kanten des Elements]) oder None (Feld misst keine Kante dieser Liste)."""
    b = os.path.basename(datei)
    for k in kanten:
        el = k.get("element")
        if k.get("datei") != b or not el or not pfad.startswith(el + "/"): continue
        sl = "band" if k["teil"].startswith("band/") else k["bauart"]
        rest = pfad[len(el) + 1:]; z = MASS_ZIEL.get((sl, rest))
        if z is None: return None
        eig = [q for q in kanten if q.get("datei") == b and q.get("element") == el]
        # schluessel (04.12.2026): MASS_ZIEL-Schluessel der Bauart - foto_suche.uebernehmen prueft damit, ob ALLE Kantenmasse des Elements gemessen sind
        return dict(element=el, bauart=k["bauart"], schluessel=sl, ziel_teil=k["baustein"] + z[0], ziel_art=z[1], groesse=z[2], kanten=eig)
    return None


def _fassaden(d, mit_pfad=False):
    """Fassaden-Dict {fid: F} aus den verschiedenen Masslisten-Huellen; mit_pfad: {fid: (F, JSON-Pfad der Fassade)} (fuer mass_ziel)."""
    if isinstance(d, dict) and isinstance(d.get("fassaden"), list): r = {F.get("id", str(k)): (F, f"fassaden/{k}") for k, F in enumerate(d["fassaden"])}
    elif isinstance(d, dict) and isinstance(d.get("fassaden"), dict): r = {k: (F, f"fassaden/{k}") for k, F in d["fassaden"].items()}
    else: r = {k: (v, k) for k, v in (d or {}).items() if isinstance(v, dict) and "o" in v and "d" in v}
    return r if mit_pfad else {k: v[0] for k, v in r.items()}


# Masslisten-Datei -> (Elementliste je Fassade, MASS_ZIEL-Schluessel der Bauart, Kantenfunktion). Eine Stelle fuer kanten_objekt, ist_kantenmass und den
# Waechter test_mass_ziel_vollstaendig.
QUELLEN = (("fenster_auto.json", "fenster", "fenster", fenster_kanten), ("oeffnungen_auto.json", "oeffnungen", "oeffnung", oeffnung_kanten),
           ("uhren_auto.json", "uhren", "uhr", uhr_kanten), ("linien_auto.json", "bauteile", "band", linien_kanten),
           ("ortsteine_auto.json", "kanten", "ortstein", ortstein_kanten), ("vorbauten_auto.json", "gruppen", "vorbau", vorbau_kanten))


def ist_kantenmass(datei, pfad):
    """Massliste-Parameter (datei 'audit/fenster_auto.json', pfad 'f00/fenster/0/u0') misst eine Kante seines Bausteins (MASS_ZIEL)? (04.12.2026:
    bauteil_korrektur.parameter_kandidaten liess die Kastenfelder u0/u1/z0/z1 eines Elements als 'Zone' weg - beim Fenster SIND sie die Oeffnungskanten,
    das Element wurde nie vollstaendig gemessen.)"""
    import re
    b = os.path.basename(datei)
    for d, feld, sl, _ in QUELLEN:
        if d != b: continue
        m = re.search(r"(?:^|/)" + re.escape(feld) + r"/\d+/(.+)$", pfad)
        return bool(m) and (sl, m.group(1)) in MASS_ZIEL
    return False


def kanten_objekt(audit_dir):
    """Alle erwarteten Kanten der Bausteine eines Objekts (Masslisten audit/*_auto.json, dieselben wie der Generator) -> Liste KANTE (id = Index)."""
    out = []
    for datei, feld, _, fn in QUELLEN:
        p = os.path.join(audit_dir, datei)
        if not os.path.exists(p): continue
        try: d = json.load(open(p))
        except Exception as e: print(f"bauart_kanten: {datei} nicht lesbar ({e}) - Baustein ohne erwartete Kanten", file=sys.stderr); continue
        for fid, (F, fpfad) in _fassaden(d, mit_pfad=True).items():
            if not all(k in F for k in ("o", "d", "n")): continue
            L = _Liste(fid, F)
            for i, e in enumerate(_j(F.get(feld)) or []):
                if not isinstance(e, dict): continue
                n0 = len(L.k); fn(L, e, i)
                for k in L.k[n0:]: k["datei"] = datei; k["element"] = f"{fpfad}/{feld}/{i}"   # Herkunft in der Massliste (mass_ziel: welches Feld misst welche Kante)
            b0 = len(out)
            for j0, k in enumerate(L.k): k["id"] = b0 + j0; k["doppel"] = [(b0 + j, a) for j, a in k["doppel"]]; out.append(k)
    return out


def kanten_zone(kanten, teil_punkte, rand=KANTE_RAND_M, w_max=WAND_W_MAX):
    """Teil-Ecken (N, 3) Weltmeter (z. B. Zonen-STL x stl_massstab/1000) -> (eigen, fremd) Kanten-ids. Je Fassadenrahmen der Kante: Teil-Ausdehnung in u und z
    (+ rand); eigen = mindestens ein Kantenpunkt darin UND das Teil liegt an dieser Fassade (|w| des Teils <= w_max, sonst ist es die Gegenseite).
    Die Wandlage w zaehlt hier nicht (die gebaute Wand kann gegen die Massliste versetzt sein, wandbezug)."""
    T = np.asarray(teil_punkte, float).reshape(-1, 3); eig, fr = [], []; cache = {}
    for k in kanten:
        o, d, n = k["rahmen"]; key = (tuple(np.round(o, 6)), tuple(np.round(d, 6)))
        if key not in cache:
            u = (T[:, :2] - o) @ d; w = (T[:, :2] - o) @ n
            cache[key] = (u.min() - rand, u.max() + rand, T[:, 2].min() - rand, T[:, 2].max() + rand, bool(np.median(np.abs(w)) <= w_max))
        u0, u1, z0, z1, an = cache[key]; P = k["uzw"]
        drin = an and bool(((P[:, 0] >= u0) & (P[:, 0] <= u1) & (P[:, 1] >= z0) & (P[:, 1] <= z1)).any())
        (eig if drin else fr).append(k["id"])
    return eig, fr


# ---------------------------------------------------------------- Projektion / Karte
def projizieren(P, R, t, f, cx, cy, tr=None):
    """Weltpunkte (N, 3) -> Pixel (N, 2) und Kameratiefe (N,) wie render_kern (x = R (X + tr) + t, u = f x/z + cx)."""
    X = np.asarray(P, float) + (0.0 if tr is None else np.asarray(tr, float).ravel()[None])
    C = X @ np.asarray(R, float).T + np.asarray(t, float).ravel()[None]; z = C[:, 2]
    zs = np.maximum(z, 1e-9)
    return np.stack([f * C[:, 0] / zs + cx, f * C[:, 1] / zs + cy], 1), z


def _welt(uzw, rahmen):
    o, d, n = rahmen; xy = o[None] + uzw[:, :1] * d[None] + uzw[:, 2:3] * n[None]
    return np.stack([xy[:, 0], xy[:, 1], uzw[:, 1]], 1)


def _oberflaeche_w(uz, w0, rahmen, kam, md, versatz, schritte=WAND_SCHRITTE):
    """w der MODELLflaeche an den Stellen uz (Fassadenrahmen): Punkt (u, z, w) projizieren, Modelltiefe am Pixel ablesen, Sehstrahl bis dahin -> 3D-Punkt,
    dessen w; wiederholt (der Strahl trifft die Flaeche nicht genau bei (u, z)). -> w je Punkt (nan = ausserhalb des Ausschnitts / kein Modell)."""
    R = np.asarray(kam["R"], float); t = np.asarray(kam["t"], float).ravel(); tr = np.zeros(3) if kam.get("tr") is None else np.asarray(kam["tr"], float).ravel()
    f, cx, cy = float(kam["f"]), float(kam["cx"]), float(kam["cy"]); y0, x0 = versatz; H, W = md.shape; o, d, n = rahmen
    w = np.full(len(uz), float(w0))
    for _ in range(schritte):
        px, z = projizieren(_welt(np.stack([uz[:, 0], uz[:, 1], w], 1), rahmen), R, t, f, cx, cy, tr)
        c = np.round(px[:, 0] - x0).astype(int); r = np.round(px[:, 1] - y0).astype(int)
        ok = (z > 0.5) & (c >= 0) & (c < W) & (r >= 0) & (r < H)
        zm = np.full(len(uz), np.nan); zm[ok] = md[r[ok], c[ok]]; ok &= np.isfinite(zm) & (zm < 1e3)
        if not ok.any(): return np.full(len(uz), np.nan)
        Xc = np.stack([(px[:, 0] - cx) * zm / f, (px[:, 1] - cy) * zm / f, zm], 1)
        Xw = (Xc - t[None]) @ R - tr[None]                                          # Welt = R^T (x - t) - tr
        w_neu = (Xw[:, :2] - o[None]) @ n
        w = np.where(ok, w_neu, np.nan)
        if not np.isfinite(w).any(): return w
        w = np.where(np.isfinite(w), w, np.nanmedian(w))
    return np.where(ok, w, np.nan)


def _mitte(k, bm):
    """Bezugsmitte einer Kante: eigene Mitte bei geschlossenem Zug (Stein, Umriss), sonst Bausteinmitte (Bandkante: Mitte zwischen Ober- und Unterkante)."""
    P = k["uzw"][:, :2]
    return P.mean(0) if np.linalg.norm(P[0] - P[-1]) < 1e-6 and len(P) > 3 else bm


def _ebene(k, mitte, s, kam, md, versatz):
    """Modellflaechen-w KANTE_REF_M neben der Kante (s = +1 von der Mitte weg = Wand, -1 zur Mitte hin = Teilflaeche) -> Median oder None."""
    P = k["uzw"][:, :2]; v = P - mitte[None]; nv = np.linalg.norm(v, axis=1)
    ref = (P + s * KANTE_REF_M * v / np.maximum(nv, 1e-9)[:, None])[:: max(1, len(P) // 200)]
    w = _oberflaeche_w(ref, 0.0, k["rahmen"], kam, md, versatz)
    return float(np.nanmedian(w)) if np.isfinite(w).sum() >= WAND_REF_MIN else None


def wandbezug(kanten, kam, md, versatz):
    """Wandlage je Baustein aus der Modelltiefe (der Generator setzt Bausteine an die GEBAUTE Wand: bauteile.wand_lokal/wandversatz_fassade, Schwabentor f00
    gemessen -0,37..-0,40 m gegen die Masslisten-Ebene). Referenz = Wandpunkte KANTE_REF_M ausserhalb der Bausteinkanten (von der Bausteinmitte weg), Median
    ihrer Modellflaechen-w. Liegt sie weiter als WAND_W_MAX von der Masslisten-Ebene (Strahl trifft eine andere Wand: Baustein der Gegenseite/verdeckt), fehlt
    der Baustein. -> {baustein: w_wand}."""
    grp = {}
    for k in kanten: grp.setdefault(k["baustein"], []).append(k)
    out = {}
    for b, ks in grp.items():
        bm = np.vstack([k["uzw"][:, :2] for k in ks]).mean(0)
        w = [x for x in (_ebene(k, _mitte(k, bm), +1.0, kam, md, versatz) for k in ks if k["art"] in ("umriss", "rahmen")) if x is not None]
        if w and abs(float(np.median(w))) <= WAND_W_MAX: out[b] = float(np.median(w))
    return out


def kantenkarte(kanten, kam, shape, versatz=(0, 0), eigen=None, ids=None, md=None, sicht_tol=SICHT_TOL_M):
    """Erwartete Kanten im Foto-Ausschnitt zeichnen. kam = dict(R, t, f, cx, cy, tr), versatz = (y0, x0) des Ausschnitts im Foto, eigen = eigene ids,
    md = Modelltiefe im Ausschnitt (Kameratiefe; inf = leer). Mit md:
      WANDBEZUG je Baustein (wandbezug; Baustein ohne plausible Wand im Ausschnitt wird nicht gezeichnet),
      ZWEI EBENEN je Kante (Doppelkante aus der Geometrie): eine Stufenkante hat eine obere und eine untere 3D-Kante (Uhrring 0,17 m vor der Wand, Nische
        0,07 m dahinter, Fensterlaibung) - beide werden gezeichnet (gleiche id), die untere/obere Ebene = Modellflaeche KANTE_REF_M zur Teilmitte hin,
      SICHT: ein Kantenpunkt nur, wenn er nicht hinter der sichtbaren Modellflaeche liegt (Kameratiefe <= md + max(sicht_tol, SICHT_REL x Tiefe)).
    Ohne md: Masslisten-Ebene, keine Sichtpruefung.
    -> dict(karte int32 (H, W) mit Kanten-id je Pixel (-1 = keine), eigen bool[n], art [n], teil [n], doppel [n], wand {baustein: w}, ebenen {id: [w...]}) oder None."""
    import cv2
    H, W = shape; K = np.full((H, W), -1, np.int32); y0, x0 = versatz
    sel = kanten if ids is None else [k for k in kanten if k["id"] in set(ids)]
    # Vorauswahl (Laufzeit, Ergebnis gleich bis auf Bausteine ganz ausserhalb): nur Bausteine, von denen ein Punkt (Masslisten-Ebene) im um die halbe Breite
    # erweiterten Ausschnitt liegt - der Wandversatz (Dezimeter) verschiebt im Bild weit weniger als die halbe Ausschnittbreite
    nah = set()
    for k in sel:
        if k["baustein"] in nah: continue
        px, z = projizieren(_welt(k["uzw"], k["rahmen"]), kam["R"], kam["t"], kam["f"], kam["cx"], kam["cy"], kam.get("tr"))
        q = px - np.array([x0, y0])[None]
        if ((z > 0.5) & (q[:, 0] >= -W / 2) & (q[:, 0] < 1.5 * W) & (q[:, 1] >= -H / 2) & (q[:, 1] < 1.5 * H)).any(): nah.add(k["baustein"])
    sel = [k for k in sel if k["baustein"] in nah]
    if not sel: return None
    wb = wandbezug(sel, kam, md, versatz) if md is not None else {}
    bm = {}
    for k in sel: bm.setdefault(k["baustein"], []).append(k["uzw"][:, :2])
    bm = {b: np.vstack(v).mean(0) for b, v in bm.items()}
    ebenen = {}
    for k in sel:
        if md is not None and k["baustein"] not in wb: continue
        w0 = wb.get(k["baustein"], 0.0); ws = [w0 + k["uzw"][:, 2]]
        if md is not None and k["art"] in ("umriss", "rahmen", "ring"):
            wi = _ebene(k, _mitte(k, bm[k["baustein"]]), -1.0, kam, md, versatz)
            if wi is not None and abs(wi - float(np.median(ws[0]))) > EBENE_MIN_M and abs(wi - w0) <= WAND_W_MAX: ws.append(np.full(len(k["uzw"]), wi))
        ebenen[k["id"]] = [round(float(np.median(x)), 3) for x in ws]
        for wl in ws:
            uzw = k["uzw"].copy(); uzw[:, 2] = wl
            px, z = projizieren(_welt(uzw, k["rahmen"]), kam["R"], kam["t"], kam["f"], kam["cx"], kam["cy"], kam.get("tr"))
            q = px.copy(); q[:, 0] -= x0; q[:, 1] -= y0
            ok = z > 0.5
            if md is not None:
                c = np.round(q[:, 0]).astype(int); r = np.round(q[:, 1]).astype(int); drin = (c >= 0) & (c < W) & (r >= 0) & (r < H)
                zm = np.full(len(z), np.inf); zm[drin] = md[r[drin], c[drin]]; zm = np.where(np.isfinite(zm), zm, np.inf)
                ok &= drin & (z <= zm + np.maximum(sicht_tol, SICHT_REL * z))
            # Teilzuege nur aus aufeinanderfolgenden gueltigen Punkten; Pixelmitte i deckt [i-0,5, i+0,5] (render_kern) -> Zeichenkoordinate = Wert
            lauf = []
            for j in range(len(q) + 1):
                if j < len(q) and ok[j]: lauf.append(q[j]); continue
                if len(lauf) >= 2: cv2.polylines(K, [np.round(np.asarray(lauf) * 16).astype(np.int32)], False, int(k["id"]), 1, cv2.LINE_8, 4)
                lauf = []
    if not (K >= 0).any(): return None
    m = max(k["id"] for k in kanten) + 1; eg = np.zeros(m, bool)
    if eigen is not None and len(eigen): eg[np.asarray(list(eigen), int)] = True
    art = [""] * m; teil = [""] * m; dop = [[] for _ in range(m)]
    for k in kanten: art[k["id"]] = k["art"]; teil[k["id"]] = k["teil"]; dop[k["id"]] = list(k["doppel"])
    return dict(karte=K, eigen=eg, art=art, teil=teil, doppel=dop, wand=wb, ebenen=ebenen)


def zusammenfassung(kanten):
    """Kurzliste je Teil (fuer Berichte und Schritt 3): {teil: {bauart, arten {art: n}, doppel n}}."""
    out = {}
    for k in kanten:
        e = out.setdefault(k["teil"], dict(bauart=k["bauart"], arten={}, doppel=0))
        e["arten"][k["art"]] = e["arten"].get(k["art"], 0) + 1; e["doppel"] += len(k["doppel"])
    return out


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Erwartete Kanten je Baustein eines Objekts auflisten (audit-Ordner)"); ap.add_argument("audit")
    a = ap.parse_args(); K = kanten_objekt(a.audit)
    for t, e in sorted(zusammenfassung(K).items()): print(t, e)
    print(f"{len(K)} Kanten, {len(zusammenfassung(K))} Teile")
