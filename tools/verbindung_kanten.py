#!/usr/bin/env python3
"""verbindung_kanten.py - VERBINDUNG ZWISCHEN ZWEI MODELLKOERPERN aus triangulierten Fotokanten (08.12.2026, Zweig lueckenschluss-1208).
Verwandt: tools/luecken_aus_kanten.py (Kettenstufe bauplan_luecken, ruft erkennen je Kiste), tools/kanten_tiefe_sweep_flaeche.py (Kanten-Tiefen-Sweep), tools/sehstrahl_freiraum.py (Freiraum-Tor), tools/ebenen_schleife.py.

Klasse (allgemein, kein Katalog): zwei Modellkoerper mit Luft dazwischen; die Fotos zeigen Kanten (First, Traufe, Wangen-Ober-/Unterkante, Kehle)
einer Flaeche, die sie verbindet (Anschlussdach Treppentuermchen -> Turmwand, Wange zwischen zwei Pfeilern, Verbindungsbau ...).
Ausloeser: Finder-Fleck (abweichungen.json, Art fehlt_kante/versetzt/fehlt_umriss) -> Kiste um den Fleck (kasten_aus_fleck).
OBERSTE REGEL: Gestalt nur aus Fotokanten. Das Modell liefert nur die zwei Koerper (Anker) und die Erklaerung schon gebauter Kanten; Wolke/LoD2 nie.

Verfahren (Hypothesen-Sweep, keine 2D-Zuordnung noetig):
  1. Ankerpunkte = Modelloberflaeche in der Kiste (Raster ANKER_M). Kandidat = Strecke Anker->Anker, deren Inneres zu >= LUFT_ANTEIL in Luft liegt
     (Abstand zur Oberflaeche >= LUFT_M, aussen laut Flaechennormale) = Bruecke ueber die Luecke (Stufe 1). Beide Enden liegen per Bau <= ANKER_M an
     einer Koerperflaeche (Anbinde-Regel <= ANBINDEN_M).
  2. Je Foto mit freier Sicht (Verdecker = Modell-Render, Strecke >= SICHT_ANTEIL sichtbar, Projektion >= L2D_MIN px): Stuetzung = Anteil der Proben,
     an denen eine richtungstreue Fotokante (<= TOL_PX, abweichungsfinder.richtungs_dt) liegt, die KEINE Modellkante erklaert (> MODELL_PX).
  3. GRUPPENSCHNITT (wie rund_aus_umriss.gruppen_schnitt): Kante nur, wenn >= FOTOS_MIN stuetzende Fotos aus >= GRUPPEN_MIN Blickwinkelgruppen
     (Sehstrahl-Richtungen > GRUPPE_GRAD auseinander) und Quote >= QUOTE_MIN; sonst keine Kante. Nachbarunterdrueckung (NMS_M).
  4. Stufe 2: von den Enden der Bruecken aus Strecken zu jeder Koerperflaeche (Kehle/Traufe an der Wand), gleiche Pruefung.
  5. Streuung: Bootstrap ueber die Fotos (BOOT x), je Wiederholung beste Hypothese im Nachbarsatz -> Std der Mitte (x, y, z).
  6. Baustein bauteile.verbindung_aus_kanten (>= 2 Segmente, Ebene/Koerper, Mindestmass, Einbindung in beide Koerper, Guard) -> Rueckprojektions-Tor
     (Kanten-F1 Foto gegen Modell in der Kiste mit/ohne Verbindung). Sonst: Fleck + Fotoauftrag mit konkretem Standpunkt (fotoauftrag).
Bibliothek (Test tools/test_verbindung_kanten.py, synthetisch zwei Klassen + Null + Gegenprobe) und Echtlauf:
  tools/py tools/verbindung_kanten.py <objekt.json> --stl <stl> --abweichungen <abweichungen.json> --fleck x,y,z --aus <ordner> [--bilder 054,047]
"""
import sys, os, json, math, glob, argparse, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ---- Konstanten (Register tools/schwellen_register.json, Klasse B = Messverfahren, keine Gestalt)
ANKER_M = 0.18        # Raster der Ankerpunkte auf der Modelloberflaeche (Startraster; Lage danach per verfeinern, Gitter 8..1 cm)
LUFT_M = 0.08         # Probe gilt als Luft, wenn >= so weit von der Modelloberflaeche (aussen)
LUFT_ANTEIL = 0.6     # Bruecke: Anteil Luftproben im Streckeninneren
L_MIN = 0.4           # kuerzeste Strecke (kuerzer = Kantenrauschen/Fuge)
N_PROBE = 16          # Proben je Strecke
TOL_PX = 2.0          # Fotokante richtungstreu naeher als so viele Pixel
VERSATZ_PX = 6.0      # Textur-Gegenprobe: Stuetzung parallel so weit daneben wird abgezogen (Kante = Linie, Textur = Flaeche)
MODELL_PX = 3.0       # ... und keine Modellkante naeher als so viele Pixel (sonst schon erklaert) - Modus "pauschal"
MODELL_MODUS = "pauschal"   # Streichung erklaerter Fotokanten: "pauschal" (Modellkante gleicher Richtungsklasse <= MODELL_PX an der Probe), "fein" (nur
                            # Fotokantenpixel, an denen eine Modellkante in Lage <= FEIN_PX UND Richtung <= FEIN_GRAD liegt), "aus" (keine Streichung)
FEIN_PX = 1.0         # Modus fein: Fotokantenpixel und naechster Modellkantenpixel so nah ...
FEIN_GRAD = 5.0       # ... und Richtung (Strukturtensor) so gleich = von der Modellkante erklaert
SICHT_ANTEIL = 0.7    # Foto zaehlt nur, wenn so viel der Strecke frei sichtbar ist (Verdecker = Modell)
L2D_MIN = 20.0        # Projektion kuerzer = Blick laengs der Kante, misst nichts
STUETZ_MIN = 0.6      # Foto stuetzt, wenn so viel der sichtbaren Proben eine unerklaerte Fotokante tragen
FOTOS_MIN = 3         # Mehrfoto
GRUPPEN_MIN = 2       # Blickwinkelgruppen (Gruppenschnitt)
GRUPPE_GRAD = 25.0    # Sehstrahl-Richtungen weiter auseinander = andere Gruppe
QUOTE_MIN = 0.5       # stuetzende / sehende Fotos = Mehrheit (wie gestalt_quelle.MEHRHEIT_SEHEND)
ANNAHME = "quote"     # Annahmeregel: "quote" (Mehrheit ALLER sehenden Fotos) | "gruppen" (Gruppen-Konsens, gruppen_konsens; Versuch 08.12.)
KONSENS_GRUPPEN = 3   # Modus gruppen: so viele Sehgruppen finden dieselbe Strecke unabhaengig (je Gruppe eigene Verfeinerung) ...
KONSENS_M = 0.03      # ... Endpunkte <= so weit von der Geraden der anderen Gruppe (Lage/Hoehe) ...
KONSENS_GRAD = 3.0    # ... Richtung <= so gleich, UND je Gruppe stuetzt die Mehrheit der DIESER Gruppe sehenden Fotos
WIDER_MAX = 0.2       # Foto sieht die Strecke frei, aber < so viel Stuetzung = Widerspruch (Rangfolge der Hypothesen)
NMS_M = 0.25          # Nachbarhypothesen (beide Enden naeher) unterdruecken
ANBINDEN_M = 0.3      # Ende einer Kante hoechstens so weit von einer Koerperflaeche
BOX_PX = 360          # Arbeitsaufloesung: Kiste auf ~so viele Pixel skaliert (nie hochskaliert)
MIN_BOX_PX = 80       # Kiste kleiner im Foto = zu fern
MAX_ANSICHTEN = 120   # Speicher (uint8-Distanzkarten je Foto)
BOOT = 40             # Bootstrap-Wiederholungen der Streuung
NB = 8                # Richtungsklassen
MAX_KANTEN = 4        # je Stufe angenommen
TOR_MEHRHEIT = 0.5    # Rueckprojektions-Tor: Anteil der Fotos (mit Bildaenderung), in denen der Kanten-F1 mit Verbindung besser ist
MAX_VERSUCHE = 25     # so viele beste Grob-Hypothesen je Stufe werden verfeinert und mit Textur-Gegenprobe geprueft
SELBE_GRAD = 30.0     # Nachbar-Hypothese derselben Fotokante: Winkel kleiner ...
SELBE_M = 0.45        # ... und ganz naeher als so viel an einer schon angenommenen Kante
# ZEUGENFILTER (08.12.2026, Zweig kamera-zeugen-1208): ein Foto zaehlt nur als Zeuge, wenn seine Kameralage am Foto belegt ist und die Kiste darin
# etwas zeigen kann - BEVOR Quote/Gruppenschnitt bewertet werden (Klasse: Messfehler-Zeugen druecken jede Mehrfoto-Messung).
ZEUGEN_FILTER = True  # aus = alter Stand (nur Vergleich)
FREIRAUM_UND = True   # Rueckprojektions-Tor UND Freiraum aus Sehstrahlen (tools/sehstrahl_freiraum.und_tor, 08.12.); aus = alter Stand
LAGE_SUCH_PX = 12     # Lage-Guete: Modellkanten gegen Fotokanten um +-so viele Pixel (Arbeitsaufloesung) verschieben ...
LAGE_GEWINN = 0.10    # ... trifft eine Verschiebung > TOL_PX um so viel (Anteil Modellkante auf Fotokante, absolut) besser als die Lage 0 = 'versetzt'
LAGE_MIN_KANTE = 200  # weniger Modellkantenpixel in der Kiste = Lage nicht messbar (Foto zaehlt dann ungeprueft, gezaehlt als 'lage_offen')
PX_JE_M_MIN = TOL_PX / LUFT_M   # Kiste 'sichtbar' nur mit >= so vielen Originalpixeln je Meter an der Kistenmitte (= 25 px/m): die Fototoleranz TOL_PX
                                # muss auf dem Objekt feiner sein als LUFT_M, sonst trennt das Foto 'Kante in der Luft' nicht von 'Kante auf der Wand'


# ---------------------------------------------------------------- Geometrie
QUELLE_MAX = 12      # je Quelle (ein Video, ein Handy-Tag, eine Fotoserie) hoechstens so viele Ansichten - Videobilder duerfen nicht dominieren


def quelle_von(nr):
    """Quelle eines Fotos: Video-ID, Handy-Tag (IMG_JJJJMMTT), eigen-Serie (Tag), sonst Praefix vor '__'."""
    import re
    m = re.search(r"video_frames_([A-Za-z0-9_-]+?)__vf", nr) or re.search(r"(VID\d{8})", nr)
    if m: return "video:" + m.group(1)
    m = re.search(r"IMG_(\d{8}_\d{2})", nr)                              # Handy/eigen: je Tag UND Stunde (ein Standort-Rundgang)
    if m: return ("eigen:" if nr.startswith("eigen") else "handy:") + m.group(1)
    return nr.split("__")[0] if "__" in nr else nr[:12]


def _blick(c, kasten):
    C = np.asarray(c.get("C") if c.get("C") is not None else -c["R"].T @ np.array(c["k"]["t"], float)); d = C - kasten.mean(0); L = float(np.linalg.norm(d))
    return math.degrees(math.atan2(d[1], d[0])) % 360, math.degrees(math.asin(np.clip(d[2] / max(L, 1e-9), -1, 1))), L


def art(nr):
    """Quellenart einer Kamera: handy / eigen / video / commons / netz / sonst."""
    q = quelle_von(nr); return q.split(":")[0] if ":" in q else ("commons" if "commons" in nr else ("netz" if nr.startswith("netz") else "sonst"))


def kamera_statistik(kams, vor, frei, kasten):
    """Zaehlung fuer den Bericht: gesamt / Kiste im Bild / freie Sicht, Hoehenwinkel (10 Grad) und Azimut (30 Grad) der freien, Quellenarten."""
    el = {}; az = {}; arten = {}; quellen = {}
    for c, _ in frei:
        a_, e_, _ = _blick(c, kasten); el[int(e_ // 10) * 10] = el.get(int(e_ // 10) * 10, 0) + 1; az[int(a_ // 30) * 30] = az.get(int(a_ // 30) * 30, 0) + 1
        arten[art(c["nr"])] = arten.get(art(c["nr"]), 0) + 1; quellen[quelle_von(c["nr"])] = quellen.get(quelle_von(c["nr"]), 0) + 1
    arten_alle = {}
    for c in kams: arten_alle[art(c["nr"])] = arten_alle.get(art(c["nr"]), 0) + 1
    return dict(gesamt=len(kams), im_bild=len(vor), frei=len(frei), arten_alle=arten_alle, arten_frei=arten, hoehenwinkel_frei=dict(sorted(el.items())),
                azimut_frei=dict(sorted(az.items())), quellen_frei=len(quellen), groesste_quellen=sorted(quellen.items(), key=lambda kv: -kv[1])[:8])


def je_quelle(frei, kasten, n_max):
    """Hoechstens n_max Ansichten je Quelle, innerhalb der Quelle ueber Hoehen-/Azimutwinkel verteilt (gleichmaessig nach Blickrichtung sortiert)."""
    if not n_max: return frei
    Q = {}
    for cg in frei: Q.setdefault(quelle_von(cg[0]["nr"]), []).append(cg)
    out = []
    for q, L in Q.items():
        L = sorted(L, key=lambda cg: _blick(cg[0], kasten)[:2])
        out += L if len(L) <= n_max else [L[i] for i in np.linspace(0, len(L) - 1, n_max).astype(int)]
    return out


def gruppen_lage(V, a, b):
    """FIRSTHOEHE JE BLICKWINKELGRUPPE (wie rund_aus_umriss.gruppen_schnitt, nicht nur Bootstrap): je Sehgruppe (>= FOTOS_MIN sehende Fotos) die Kante
    nur mit den Fotos dieser Gruppe verfeinern -> Mitte z und Endhoehen je Gruppe, Spannweite ueber die Gruppen."""
    S, _ = stuetzung(V, a[None], b[None]); vis = np.nonzero(S[0])[0]
    if not len(vis): return dict(gruppen=[], spannweite_z=None)
    g = gruppen(np.array([V[k]["blick"] for k in vis])); out = []
    for G in sorted(set(g.tolist())):
        idx = vis[g == G]
        if len(idx) < FOTOS_MIN: continue
        w = np.zeros(len(V)); w[idx] = 1.0; a_, b_ = verfeinern(V, a[None], b[None], 0, schritte=(0.08, 0.04, 0.02, 0.01), gewicht=w)
        S2, An2 = stuetzung(V, a_[None], b_[None]); st = int(((S2[0] & (An2[0] >= STUETZ_MIN))[idx]).sum())
        out.append(dict(az=round(float(np.median([V[k]["az"] for k in idx])), 0), el=round(float(np.median([V[k]["el"] for k in idx])), 0), n=int(len(idx)),
                        stuetzt=st, z_mitte=round(float(0.5 * (a_[2] + b_[2])), 3), z_enden=[round(float(a_[2]), 3), round(float(b_[2]), 3)],
                        quellen=len(set(quelle_von(V[k]["nr"]) for k in idx))))
    tr = [o for o in out if o["stuetzt"] >= max(FOTOS_MIN, 0.5 * o["n"])]
    zs = [o["z_mitte"] for o in tr]
    return dict(gruppen=out, gruppen_mit_mehrheit=len(tr), spannweite_z=(round(max(zs) - min(zs), 3) if len(zs) >= 2 else None))


def gruppen_konsens(V, a, b):
    """GRUPPEN-KONSENS (Alternative zur Quote ueber alle Fotos, wie rund_aus_umriss.gruppen_schnitt): Sehgruppen (gruppen(), >= FOTOS_MIN sehende Fotos)
    verfeinern die Strecke je fuer sich (nur eigene Fotos, mit Textur-Gegenprobe). Gruppe traegt, wenn die Mehrheit ihrer sehenden Fotos an IHRER Lage
    stuetzt (>= FOTOS_MIN). Konsens = groesste Menge tragender Gruppen, deren Strecken zu einer Bezugsgruppe passen (beide Enden <= KONSENS_M von deren
    Geraden, Richtung <= KONSENS_GRAD). ok, wenn >= KONSENS_GRUPPEN. -> dict(ok, n_konsens, gruppen=[...])."""
    S, _ = stuetzung(V, a[None], b[None]); vis = np.nonzero(S[0])[0]; out = []
    if len(vis):
        g = gruppen(np.array([V[k]["blick"] for k in vis]))
        for G in sorted(set(g.tolist())):
            idx = vis[g == G]
            if len(idx) < FOTOS_MIN: out.append(dict(az=round(float(np.median([V[k]["az"] for k in idx]))), n=int(len(idx)), stuetzt=None, traegt=False)); continue
            w = np.zeros(len(V)); w[idx] = 1.0; a_, b_ = verfeinern(V, a[None], b[None], 0, gewicht=w)
            S2, An2 = stuetzung(V, a_[None], b_[None]); n_ = int(S2[0][idx].sum()); st = int(((S2[0] & (An2[0] >= STUETZ_MIN))[idx]).sum())
            out.append(dict(az=round(float(np.median([V[k]["az"] for k in idx]))), el=round(float(np.median([V[k]["el"] for k in idx]))), n=n_, stuetzt=st,
                            traegt=bool(n_ >= FOTOS_MIN and st >= max(FOTOS_MIN, 0.5 * n_)), a=a_.round(3).tolist(), b=b_.round(3).tolist(),
                            z_mitte=round(float(0.5 * (a_[2] + b_[2])), 3)))
    T = [o for o in out if o["traegt"]]; best = []
    def passt(o, r):
        A, B = np.array(r["a"]), np.array(r["b"]); d = (B - A) / np.linalg.norm(B - A); e = np.array(o["b"]) - np.array(o["a"]); e /= np.linalg.norm(e)
        if math.degrees(math.acos(min(1.0, abs(float(d @ e))))) > KONSENS_GRAD: return False
        return all(np.linalg.norm((P - A) - ((P - A) @ d) * d) <= KONSENS_M for P in (np.array(o["a"]), np.array(o["b"])))
    for r in T:
        C = [o for o in T if o is r or passt(o, r)]
        if len(C) > len(best): best = C
    for o in out: o["im_konsens"] = any(o is c for c in best)
    return dict(ok=len(best) >= KONSENS_GRUPPEN, n_konsens=len(best), n_tragend=len(T), gruppen=out)


def kasten_aus_fleck(b, rand=1.0):
    """Kiste um einen Finder-Fleck: dessen 'kasten' (oder 'mitte') + rand je Seite."""
    if b.get("kasten"): lo, hi = np.array(b["kasten"][0], float), np.array(b["kasten"][1], float)
    else: lo = hi = np.array(b["mitte"], float)
    return np.vstack([np.minimum(lo, hi) - rand, np.maximum(lo, hi) + rand])


def _klippen(T, N, lo, hi):
    """Dreiecke auf die Kiste zuschneiden (Sutherland-Hodgman je Dreieck, 6 Ebenen) -> Dreiecke (Faecher) + Normalen. Grosse Wandflaechen werden so nur
    im Kistenteil beprobt (sonst duenne Proben -> Wandpunkte galten als Luft)."""
    TT, NN = [], []
    for tri, n in zip(T, N):
        poly = [p for p in tri]
        for ax in range(3):
            for g, s_ in ((lo[ax], 1.0), (hi[ax], -1.0)):
                if not poly: break
                out = []
                for i in range(len(poly)):
                    p, q = poly[i], poly[(i + 1) % len(poly)]; dp, dq = s_ * (p[ax] - g), s_ * (q[ax] - g)
                    if dp >= 0: out.append(p)
                    if dp * dq < 0: out.append(p + (q - p) * (dp / (dp - dq)))
                poly = out
        for i in range(1, len(poly) - 1): TT.append([poly[0], poly[i], poly[i + 1]]); NN.append(n)
    if not TT: raise ValueError("keine Modellflaeche in der Kiste")
    return np.array(TT, float), np.array(NN, float)


class Oberflaeche:
    """Modelloberflaeche in der Kiste: dichte Flaechenproben (KD-Baum) fuer Abstand + Seite (aussen/innen per Flaechennormale)."""
    def __init__(self, mesh, kasten, dicht=0.02, rand=0.6):
        from scipy.spatial import cKDTree
        lo, hi = kasten[0] - rand, kasten[1] + rand; T = np.asarray(mesh.triangles)
        sel = np.nonzero(((T.max(1) >= lo) & (T.min(1) <= hi)).all(1))[0]
        if not len(sel): raise ValueError("keine Modellflaeche in der Kiste")
        T, N = _klippen(T[sel], np.asarray(mesh.face_normals)[sel], lo, hi)
        A = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1)
        n = np.maximum(1, np.ceil(A / dicht ** 2)).astype(int)
        fi = np.repeat(np.arange(len(T)), n); r = np.random.default_rng(0).random((len(fi), 2)); m = r.sum(1) > 1; r[m] = 1 - r[m]
        P = T[fi, 0] + r[:, :1] * (T[fi, 1] - T[fi, 0]) + r[:, 1:] * (T[fi, 2] - T[fi, 0])
        self.P, self.N = np.vstack([P, T.reshape(-1, 3)]), np.vstack([N[fi], np.repeat(N, 3, 0)]); self.baum = cKDTree(self.P)
        self.kasten = kasten

    def abstand(self, X):
        """-> (Abstand, aussen: bool)."""
        X = np.asarray(X, float); sh = X.shape[:-1]; Xf = X.reshape(-1, 3)
        d, i = self.baum.query(Xf, k=1); s = ((Xf - self.P[i]) * self.N[i]).sum(1)
        return d.reshape(sh), (s > -1e-6).reshape(sh)

    def anker(self, schritt=ANKER_M):
        """Ankerpunkte: Oberflaechenproben in der Kiste, auf ein Raster schritt ausgeduennt."""
        lo, hi = self.kasten; m = ((self.P >= lo) & (self.P <= hi)).all(1); P, N = self.P[m], self.N[m]
        if not len(P): return P, N
        k = np.floor((P - lo) / schritt).astype(np.int64); _, u = np.unique(k, axis=0, return_index=True)
        return P[u], N[u]


def luft_anteil(O, A, B, n=8):
    f = np.linspace(0.15, 0.85, n); X = A[:, None, :] + f[None, :, None] * (B - A)[:, None, :]
    d, au = O.abstand(X); return ((d >= LUFT_M) & au).mean(1)


# ---------------------------------------------------------------- Ansichten
def _projiz(R, t, rv, f, cx, cy, X):
    Xc = (np.asarray(X, float) + rv) @ R.T + t; z = Xc[..., 2]
    with np.errstate(divide="ignore", invalid="ignore"): u = f * Xc[..., 0] / z + cx; v = f * Xc[..., 1] / z + cy
    return u, v, z


def erklaerte_fotokanten(Ef, wF, Em):
    """Modus fein: Fotokantenpixel, die eine Modellkante ERKLAERT = naechster Modellkantenpixel <= FEIN_PX entfernt UND Kantenrichtung (Strukturtensor,
    mod 180) <= FEIN_GRAD gleich. Eine Modellkante, die die Fotokante nur kreuzt oder 2-3 px daneben parallel laeuft, erklaert nichts."""
    import abweichungsfinder as AF
    if not Em.any() or not Ef.any(): return np.zeros_like(Ef, bool)
    d, lab = cv2.distanceTransformWithLabels((~Em).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(Em); wM = AF.richtung(Em); wn = wM[ys[np.clip(lab - 1, 0, len(ys) - 1)], xs[np.clip(lab - 1, 0, len(xs) - 1)]]
    dw = np.abs(wF - wn); dw = np.minimum(dw, 180.0 - dw)
    return Ef & (d <= FEIN_PX) & (dw <= FEIN_GRAD)


def ansicht(nr, k, bild, ray, mesh_rv, kasten, quelle=""):
    """Eine Kamera fuer die Kiste vorbereiten. k = Kamera wie K-*.json['kamera'], bild = BGR in Originalgroesse (oder Pfad), ray/mesh_rv = Intersector
    und Netz im Kamerarahmen (Modell + rahmen_verschiebung). -> dict oder (None, grund)."""
    import abweichungsfinder as AF
    R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); t = np.array(k["t"], float); rv = np.asarray(k.get("rahmen_verschiebung") or [0, 0, 0], float)
    W0, H0 = int(k["bild"][0]), int(k["bild"][1]); f0 = float(k["f_px"]); cx0 = float(k.get("cx", W0 / 2)); cy0 = float(k.get("cy", H0 / 2))
    E = np.array([[x, y, z] for x in kasten[:, 0] for y in kasten[:, 1] for z in kasten[:, 2]])
    u, v, z = _projiz(R, t, rv, f0, cx0, cy0, E)
    if (z <= 0.5).any(): return None, "Kiste hinter/an der Kamera"
    gr = max(u.max() - u.min(), v.max() - v.min()); s = min(1.0, BOX_PX / gr)
    if gr * s < MIN_BOX_PX: return None, f"Kiste zu klein im Foto ({gr:.0f} px)"
    u0, u1, v0, v1 = u.min() * s, u.max() * s, v.min() * s, v.max() * s; W, H = int(round(W0 * s)), int(round(H0 * s))
    m_ = 0.15 * gr * s; x0, x1 = int(max(0, u0 - m_)), int(min(W, u1 + m_)); y0, y1 = int(max(0, v0 - m_)), int(min(H, v1 + m_))
    if (min(u1, W) - max(u0, 0)) * (min(v1, H) - max(v0, 0)) < 0.6 * (u1 - u0) * (v1 - v0): return None, "Kiste nicht im Bild"
    if isinstance(bild, str): bild = cv2.imread(bild)
    if bild is None: return None, "Foto fehlt"
    f, cx, cy = f0 * s, cx0 * s, cy0 * s; k1 = float(k.get("k1") or 0.0)
    im = cv2.resize(bild, (W, H), interpolation=cv2.INTER_AREA) if s < 1 else bild
    if k1:
        Km = np.array([[f, 0, cx], [0, f, cy], [0, 0, 1.0]]); im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
    im = im[y0:y1, x0:x1]; h, w = im.shape[:2]; cx -= x0; cy -= y0
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); Ef = AF.otsu_canny(gray)
    # Render im Ausschnitt
    uu, vv = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    dc = np.stack([(uu - cx) / f, (vv - cy) / f, np.ones_like(uu)], -1).reshape(-1, 3); dw = dc @ R; dw /= np.linalg.norm(dw, axis=1, keepdims=True)
    C = -R.T @ t; O = np.broadcast_to(C, dw.shape).copy()
    fid = ray.intersects_first(O, dw).reshape(h, w); hit = fid >= 0
    # NIE STILL (08.12.2026, kamera-zeugen-1208): Kiste liegt im Bild und enthaelt Modellflaeche - trifft der Render nichts, liegt das Modell nicht dort
    # (Diagnose: Modell falsch zentriert, 461 von 572 Ansichten leer, zaehlten als 'sieht frei' -> Quote 0,13). Ansicht verwerfen, Grund gezaehlt.
    if not hit.any(): return None, "Modell-Render leer"
    Fn = np.asarray(mesh_rv.face_normals); V0 = np.asarray(mesh_rv.triangles[:, 0]); fh = fid[hit]; Dh = dw.reshape(h, w, 3)[hit]
    nn = Fn[fh]; den = (Dh * nn).sum(1); den[np.abs(den) < 1e-9] = 1e-9; tw = ((V0[fh] - C) * nn).sum(1) / den
    dcz = dc.reshape(h, w, 3)[hit]; depth = np.full((h, w), np.nan, np.float32); depth[hit] = tw * dcz[:, 2] / np.linalg.norm(dcz, axis=1)
    nrm = np.zeros((h, w, 3), np.float32); nrm[hit] = nn * -np.sign(den)[:, None]
    ms, mi, mw = AF.modellkanten(hit, depth, nrm); Em = ms | mi | mw
    wF = AF.richtung(Ef); dF, _ = AF.richtungs_dt(Ef, wF, NB); dM, _ = AF.richtungs_dt(Em, AF.richtung(Em), NB) if Em.any() else ([np.full((h, w), 255, np.float32)] * NB, None)
    erkl = erklaerte_fotokanten(Ef, wF, Em); dFu, _ = AF.richtungs_dt(Ef & ~erkl, wF, NB)
    q = lambda L: np.stack([np.clip(np.asarray(d), 0, 255).astype(np.uint8) for d in L])
    Cm = C - rv; mitte = kasten.mean(0); rd = Cm - mitte; rd /= np.linalg.norm(rd); dFq = q(dF)
    return dict(nr=nr, R=R, t=t, rv=rv, f=f, cx=cx, cy=cy, w=w, h=h, ox=x0, oy=y0, s=s, depth=depth, dF=dFq, dM=q(dM), dFu=q(dFu), n_erklaert=int(erkl.sum()), Ef=Ef, Em=Em, Eu=ms,
                C=Cm, blick=rd, az=math.degrees(math.atan2(rd[1], rd[0])) % 360, el=math.degrees(math.asin(np.clip(rd[2], -1, 1))), quelle=quelle,
                lage=lage_guete(Em, dFq), px_je_m=round(f0 / max(float(np.linalg.norm(Cm - mitte)), 1e-6), 1)), ""


def lage_guete(Em, dF, such=None, tol=None):
    """LAGE-GUETE einer Kamera aus der Rueckprojektion (keine SfM-Zahl): Anteil der Modellkantenpixel Em, die richtungstreu <= tol px auf einer Fotokante
    liegen (dF = richtungs_dt der Fotokanten, je Richtungsklasse), fuer die Lage 0 und fuer jede ganzzahlige Verschiebung bis +-such px. Liegt das beste
    Ergebnis bei einer Verschiebung > tol und um >= LAGE_GEWINN hoeher, passt das Modell ERST verschoben aufs Foto = Kamera versetzt (Pose oder Rahmen),
    ihre Stuetzung an der Kiste misst neben der Kante. -> dict(n_kante, anteil0, anteil_best, dx, dy, versatz_px, gewinn, versetzt, messbar)."""
    import abweichungsfinder as AF
    such = LAGE_SUCH_PX if such is None else such; tol = TOL_PX if tol is None else tol
    ys, xs = np.nonzero(Em); n = int(len(ys))
    if n < LAGE_MIN_KANTE: return dict(n_kante=n, messbar=False, versetzt=False)
    b = (AF.richtung(Em)[ys, xs] // (180.0 / NB)).astype(np.int64) % NB; H, W = Em.shape; best = (-1.0, 0, 0); a0 = 0.0
    for dy in range(-such, such + 1):
        for dx in range(-such, such + 1):
            u, v = xs + dx, ys + dy; m = (u >= 0) & (v >= 0) & (u < W) & (v < H)
            if m.sum() < 0.5 * n: continue
            an = float((dF[b[m], v[m], u[m]] <= tol).mean())
            if dx == 0 and dy == 0: a0 = an
            if an > best[0] + 1e-9 or (abs(an - best[0]) <= 1e-9 and math.hypot(dx, dy) < math.hypot(best[1], best[2])): best = (an, dx, dy)
    vp = math.hypot(best[1], best[2]); g = best[0] - a0
    return dict(n_kante=n, messbar=True, anteil0=round(a0, 3), anteil_best=round(best[0], 3), dx=best[1], dy=best[2], versatz_px=round(vp, 1),
                gewinn=round(g, 3), versetzt=bool(vp > tol and g >= LAGE_GEWINN))


def zeuge(a):
    """Darf diese Ansicht als Zeuge zaehlen? -> (ok, grund). Nein, wenn die Lage-Guete 'versetzt' meldet (Modell passt erst verschoben aufs Foto) oder die
    Kiste zu grob aufgeloest ist (< PX_JE_M_MIN Originalpixel je Meter). Nicht messbare Lage (wenige Modellkanten) zaehlt, wird aber gezaehlt."""
    L = a.get("lage") or {}
    if L.get("versetzt"): return False, f"versetzt {L['versatz_px']} px (Anteil {L['anteil0']} -> {L['anteil_best']})"
    if a.get("px_je_m") is not None and a["px_je_m"] < PX_JE_M_MIN: return False, f"zu grob {a['px_je_m']} px/m < {PX_JE_M_MIN:.0f}"
    return True, ("lage_offen" if not L.get("messbar", True) else "")


def zeugen_filtern(V):
    """Ansichten ohne Zeugenrecht (zeuge) entfernen, BEVOR Quote/Gruppen bewertet werden. Idempotent. -> (V_ok, zaehlung je Grundklasse)."""
    if not ZEUGEN_FILTER: return V, dict(aus=True)
    out, z = [], {}
    for a in V:
        ok, g = zeuge(a); k_ = g.split(" ")[0] if g else "ok"; z[k_] = z.get(k_, 0) + 1
        if ok: out.append(a)
    z["ausgeschlossen"] = [a["nr"] for a in V if not zeuge(a)[0]][:40]
    return out, z


def kiste_sichtbar(k, kasten, ray, px_min=None):
    """KISTEN-SICHTBARKEIT vor jeder Bildarbeit: Kiste vor der Kamera, im Bild >= MIN_BOX_PX gross, an der Kistenmitte >= px_min Originalpixel je Meter
    (Standard PX_JE_M_MIN) und der Strahl Kamera -> Kistenmitte trifft das Modell nicht weit vor der Kiste (freie Sicht). k = Kamera (K-*.json 'kamera'),
    ray = Intersector des Netzes im Kamerarahmen (Modell + rahmen_verschiebung). -> (ok, grund, groesse_px, px_je_m)."""
    px_min = PX_JE_M_MIN if px_min is None else px_min
    R, _ = cv2.Rodrigues(np.array(k["rvec"], float)); t = np.array(k["t"], float); rv = np.asarray(k.get("rahmen_verschiebung") or [0, 0, 0], float)
    W0, H0 = float(k["bild"][0]), float(k["bild"][1]); f0 = float(k["f_px"])
    E = np.array([[x, y, z] for x in kasten[:, 0] for y in kasten[:, 1] for z in kasten[:, 2]])
    u, v, z = _projiz(R, t, rv, f0, float(k.get("cx", W0 / 2)), float(k.get("cy", H0 / 2)), E)
    if (z <= 0.5).any(): return False, "Kiste hinter/an der Kamera", 0.0, 0.0
    gr = float(max(u.max() - u.min(), v.max() - v.min()))
    if gr < MIN_BOX_PX: return False, f"Kiste zu klein im Foto ({gr:.0f} px)", gr, 0.0
    if not (u.min() > -0.2 * gr and v.min() > -0.2 * gr and u.max() < W0 + 0.2 * gr and v.max() < H0 + 0.2 * gr): return False, "Kiste nicht im Bild", gr, 0.0
    Cc = -R.T @ t; M_ = kasten.mean(0) + rv; d = M_ - Cc; L = float(np.linalg.norm(d)); pm = f0 / max(L, 1e-6)
    if pm < px_min: return False, f"zu grob ({pm:.1f} px/m < {px_min:.0f})", gr, pm
    if ray is not None:
        loc, _, _ = ray.intersects_location([Cc], [d / L], multiple_hits=False)
        if len(loc) and np.linalg.norm(loc[0] - Cc) < L - 0.6 * float(np.linalg.norm(kasten[1] - kasten[0])): return False, "Mittelpunktstrahl verdeckt", gr, pm
    return True, "", gr, pm


GPU_MIN_STRECKEN = 64    # ab so vielen Strecken je Aufruf rechnet stuetzung auf der GPU (darunter kostet der Kernelstart mehr als die Rechnung)
GPU_PROBEN_JE_BLOCK = 6_000_000   # Ansichten x Strecken x Proben je GPU-Block (Speicher: ~40 Byte je Probe in float64 -> ~240 MB)
_GPU_STAPEL = {}


def _gpu_geraet():
    """CUDA-Geraet fuer stuetzung, wenn torch + CUDA da und nicht abgeschaltet (RCPARK_VK_GPU=0); sonst None (CPU-Weg, gleiches Ergebnis)."""
    if os.environ.get("RCPARK_VK_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def _gpu_stapel(V, dev):
    """Ansichten EINMAL auf die GPU: Treffermaske je Richtungsklasse (uint8-Abstandskarten sind ganzzahlig -> Vergleich exakt wie auf der CPU), Tiefe,
    Kameraparameter. Zwischenspeicher je Ansichtsliste (id), hoechstens 2 Stapel."""
    import torch
    key = (tuple(id(a) for a in V), MODELL_MODUS)
    if key in _GPU_STAPEL: return _GPU_STAPEL[key]
    while len(_GPU_STAPEL) >= 2: _GPU_STAPEL.pop(next(iter(_GPU_STAPEL)))
    Hm, Wm = max(a["h"] for a in V), max(a["w"] for a in V); n = len(V)
    M = torch.zeros((n, NB, Hm, Wm), dtype=torch.bool, device=dev); D = torch.full((n, Hm, Wm), float("nan"), dtype=torch.float32, device=dev)
    for j, a in enumerate(V):
        if MODELL_MODUS == "fein": m = a["dFu"] <= TOL_PX
        elif MODELL_MODUS == "aus": m = a["dF"] <= TOL_PX
        else: m = (a["dF"] <= TOL_PX) & (a["dM"] > MODELL_PX)
        M[j, :, :a["h"], :a["w"]] = torch.from_numpy(np.ascontiguousarray(m)).to(dev); D[j, :a["h"], :a["w"]] = torch.from_numpy(np.ascontiguousarray(a["depth"])).to(dev)
    T = lambda k_, sh=(): torch.tensor(np.array([np.asarray(a[k_], float).reshape(sh) if sh else float(a[k_]) for a in V]), dtype=torch.float64, device=dev)
    S = dict(M=M, D=D, R=T("R", (3, 3)), t=T("t", (3,)), rv=T("rv", (3,)), f=T("f"), cx=T("cx"), cy=T("cy"), w=T("w"), h=T("h"), Hm=Hm, Wm=Wm)
    _GPU_STAPEL[key] = S; return S


def _stuetzung_gpu(V, A, B, gegen, dev):
    """Wie _stuetzung_cpu, alle Ansichten auf einmal (torch, float64 fuer die Projektion). Ergebnis gleich bis auf Rundung an Pixelgrenzen."""
    import torch
    S = _gpu_stapel(V, dev); nv_ = len(V); n = len(A); NBt = NB
    R, t, rv, f, cx, cy, w, h = S["R"], S["t"], S["rv"], S["f"][:, None, None], S["cx"][:, None, None], S["cy"][:, None, None], S["w"][:, None, None], S["h"][:, None, None]
    sieht = np.zeros((n, nv_), bool); ant = np.zeros((n, nv_), np.float32)
    fr = torch.tensor(np.linspace(0.05, 0.95, N_PROBE), dtype=torch.float64, device=dev)
    blk = max(1, int(GPU_PROBEN_JE_BLOCK // (nv_ * N_PROBE)))
    vi = torch.arange(nv_, device=dev)[:, None, None]
    def proj(X):                                                  # X (m, P, 3) -> u, v, z (V, m, P); gleiche Rechenfolge wie _projiz
        Xc = torch.einsum("vij,vmpj->vmpi", R, X[None] + rv[:, None, None, :]) + t[:, None, None, :]; z = Xc[..., 2]
        return f * Xc[..., 0] / z + cx, f * Xc[..., 1] / z + cy, z
    def idx(px, lim):                                             # np.clip(nan_to_num(x).astype(int64), 0, lim-1); Werte ausserhalb sind ohnehin nicht 'frei'
        q = torch.nan_to_num(px, nan=0.0).clamp(-1.0, 1e7).to(torch.int64).clamp(min=0)
        return torch.minimum(q, (lim - 1).to(torch.int64))
    for k in range(0, n, blk):
        Ak = torch.tensor(A[k:k + blk], dtype=torch.float64, device=dev); Bk = torch.tensor(B[k:k + blk], dtype=torch.float64, device=dev); m = len(Ak)
        X = Ak[:, None, :] + fr[None, :, None] * (Bk - Ak)[:, None, :]
        u, v, z = proj(X); ua, va, _ = proj(Ak[:, None, :]); ub, vb, _ = proj(Bk[:, None, :])
        du, dv = (ub - ua)[..., 0], (vb - va)[..., 0]; l2 = torch.hypot(du, dv)
        wink = torch.remainder(torch.rad2deg(torch.atan2(du, -dv)), 180.0); b = torch.remainder(torch.div(wink, 180.0 / NBt, rounding_mode="floor").to(torch.int64), NBt)
        ok = (z > 0.1) & (u >= 0) & (v >= 0) & (u < w) & (v < h)
        pu, pv = idx(u, w), idx(v, h)
        dm = S["D"][vi, pv, pu].double(); frei = ok & (torch.isnan(dm) | (z <= dm + torch.clamp(0.01 * z, min=0.1)))
        bb = b[..., None].expand_as(pu)
        def treffer(px, py): return frei & S["M"][vi, bb, idx(py, h), idx(px, w)]
        tr = treffer(u, v); nf = torch.clamp(frei.sum(-1), min=1)
        if gegen and VERSATZ_PX > 0:
            nu, nvv = (-dv / torch.clamp(l2, min=1e-9))[..., None], (du / torch.clamp(l2, min=1e-9))[..., None]
            neben = torch.minimum(treffer(u + VERSATZ_PX * nu, v + VERSATZ_PX * nvv).sum(-1), treffer(u - VERSATZ_PX * nu, v - VERSATZ_PX * nvv).sum(-1))
        else: neben = 0
        sieht[k:k + m] = ((frei.sum(-1) >= SICHT_ANTEIL * N_PROBE) & (l2 >= L2D_MIN)).T.cpu().numpy()
        ant[k:k + m] = torch.clamp((tr.sum(-1) - neben) / nf, 0, 1).T.float().cpu().numpy()
    return sieht, ant


def stuetzung(V, A, B, gegen=True):
    """Je Strecke (A[i], B[i]) und Ansicht: (sieht, anteil). Ab GPU_MIN_STRECKEN Strecken auf der GPU (_stuetzung_gpu, 09.12.2026: 30 % der Laufzeit von
    luecken_aus_kanten), sonst/ohne CUDA _stuetzung_cpu (gleiches Ergebnis, Gegenprobe tools/test_verbindung_kanten_gpu.py)."""
    A, B = np.asarray(A, float), np.asarray(B, float)
    dev = _gpu_geraet() if len(A) >= GPU_MIN_STRECKEN and len(V) else None
    if dev is not None: return _stuetzung_gpu(V, A, B, gegen, dev)
    return _stuetzung_cpu(V, A, B, gegen)


def _stuetzung_cpu(V, A, B, gegen=True):
    """Je Strecke (A[i], B[i]) und Ansicht: (sieht: bool, anteil: float). Sieht = >= SICHT_ANTEIL der Proben frei + Projektion >= L2D_MIN px.
    gegen=False: ohne Textur-Gegenprobe (grobe Suche auf dem Ankerraster - dort liegt die Hypothese oft einige Pixel neben der Kante, die Gegenprobe
    wuerde sie toeten); Annahme, letzte Verfeinerung und Streuung immer MIT Gegenprobe."""
    n = len(A); f = np.linspace(0.05, 0.95, N_PROBE); X = A[:, None, :] + f[None, :, None] * (B - A)[:, None, :]
    sieht = np.zeros((n, len(V)), bool); ant = np.zeros((n, len(V)), np.float32)
    for j, a in enumerate(V):
        u, v, z = _projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], X)
        ua, va, _ = _projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], A); ub, vb, _ = _projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], B)
        du, dv = ub - ua, vb - va; l2 = np.hypot(du, dv)
        wink = np.degrees(np.arctan2(du, -dv)) % 180.0; b = (wink // (180.0 / NB)).astype(np.int64) % NB      # Normalenrichtung der Strecke (wie richtung())
        ok = (z > 0.1) & (u >= 0) & (v >= 0) & (u < a["w"]) & (v < a["h"])
        pu = np.clip(np.nan_to_num(u, nan=0).astype(np.int64), 0, a["w"] - 1); pv = np.clip(np.nan_to_num(v, nan=0).astype(np.int64), 0, a["h"] - 1)
        dm = a["depth"][pv, pu]; frei = ok & (np.isnan(dm) | (z <= dm + np.maximum(0.1, 0.01 * z)))
        bb = np.broadcast_to(b[:, None], pu.shape)
        def treffer(px, py):
            qu = np.clip(np.nan_to_num(px, nan=0).astype(np.int64), 0, a["w"] - 1); qv = np.clip(np.nan_to_num(py, nan=0).astype(np.int64), 0, a["h"] - 1)
            if MODELL_MODUS == "fein": return frei & (a["dFu"][bb, qv, qu] <= TOL_PX)
            if MODELL_MODUS == "aus": return frei & (a["dF"][bb, qv, qu] <= TOL_PX)
            return frei & (a["dF"][bb, qv, qu] <= TOL_PX) & (a["dM"][bb, qv, qu] > MODELL_PX)
        tr = treffer(u, v); nf = np.maximum(frei.sum(1), 1)
        # KANTE STATT TEXTUR: dieselbe Probe parallel um +-VERSATZ_PX versetzt. Eine echte Kante traegt nur auf der Linie, Mauerwerk/Laub ueberall
        # (Echtlauf 1: 394 Bruecken vor Quadertextur). Stuetzung = Anteil auf der Linie minus KLEINERER Anteil daneben (eine Seite einer Kante ist ruhig;
        # mit dem groesseren starben auch echte Kanten vor Mauerwerk, Echtlauf 2: 0 von 25).
        nu, nv = (-dv / np.maximum(l2, 1e-9))[:, None], (du / np.maximum(l2, 1e-9))[:, None]
        neben = (np.minimum(treffer(u + VERSATZ_PX * nu, v + VERSATZ_PX * nv).sum(1), treffer(u - VERSATZ_PX * nu, v - VERSATZ_PX * nv).sum(1))
                 if gegen and VERSATZ_PX > 0 else 0)                              # 0 = Gegenprobe aus (nur Test-Beweis)
        sieht[:, j] = (frei.sum(1) >= SICHT_ANTEIL * N_PROBE) & (l2 >= L2D_MIN); ant[:, j] = np.clip((tr.sum(1) - neben) / nf, 0, 1)
    return sieht, ant


def gruppen(blicke, grad=GRUPPE_GRAD):
    """Gierige Gruppierung der Sehstrahl-Richtungen: neue Gruppe, wenn > grad von allen Gruppenkernen. -> Gruppennummer je Blick."""
    kerne, g = [], []
    c = math.cos(math.radians(grad))
    for d in blicke:
        j = next((i for i, k in enumerate(kerne) if float(d @ k) >= c), None)
        if j is None: kerne.append(d); j = len(kerne) - 1
        g.append(j)
    return np.array(g, int)


def bewerten(sieht, ant, V):
    """-> je Strecke dict-Werte: n_sicht, n_stuetz, quote, n_gruppen, wert, ok."""
    st = sieht & (ant >= STUETZ_MIN); ns = sieht.sum(1); nt = st.sum(1); q = np.where(ns > 0, nt / np.maximum(ns, 1), 0.0)
    BL = np.array([a["blick"] for a in V]); ng = np.zeros(len(sieht), int)
    for i in np.nonzero(nt >= FOTOS_MIN)[0]: ng[i] = len(set(gruppen(BL[st[i]]).tolist()))
    nw = (sieht & (ant < WIDER_MAX)).sum(1)                                   # Widerspruch: Foto sieht die Stelle frei, dort liegt aber keine Fotokante
    wert = (sieht * (ant - 0.5)).sum(1)                                       # Schnitt der Sehebenen: eine Nachbar-Hypothese, die nur in den Sehebenen
    ok = (nt >= FOTOS_MIN) & (ng >= GRUPPEN_MIN) & (q >= QUOTE_MIN)           # einiger Fotos liegt, verliert in den anderen (Stuetzung < 1/2 zaehlt negativ)
    if ANNAHME == "gruppen": ok = (nt >= FOTOS_MIN) & (ng >= KONSENS_GRUPPEN)  # nur Vorauswahl; Annahme entscheidet gruppen_konsens (segment_info)
    return dict(n_sicht=ns, n_stuetz=nt, n_wider=nw, quote=q, n_gruppen=ng, wert=wert, ok=ok, st=st)


def _gleich(a1, b1, a2, b2, tol=NMS_M):
    return (np.linalg.norm(a1 - a2) <= tol and np.linalg.norm(b1 - b2) <= tol) or (np.linalg.norm(a1 - b2) <= tol and np.linalg.norm(b1 - a2) <= tol)


def _selbe_kante(a1, b1, a2, b2):
    """Strecke 1 nutzt dieselben Fotokanten wie Strecke 2: fast parallel (< SELBE_GRAD) und alle Punkte <= SELBE_M von Strecke 2 (Nachbar-Hypothese,
    die nur in den Sehebenen einiger Fotos liegt). Parallele Kanten weiter als SELBE_M (Ober-/Unterkante, First/Traufe) bleiben getrennt."""
    d1, d2 = (b1 - a1) / np.linalg.norm(b1 - a1), (b2 - a2) / np.linalg.norm(b2 - a2)
    if abs(float(d1 @ d2)) < math.cos(math.radians(SELBE_GRAD)): return False
    X = a1 + np.linspace(0, 1, 9)[:, None] * (b1 - a1); t = (X - a2) @ (b2 - a2) / float((b2 - a2) @ (b2 - a2))
    if t.max() < 0 or t.min() > 1: return False                             # keine Ueberlappung laengs der Kante: zwei Kanten hintereinander
    return float(np.linalg.norm(X - (a2 + t[:, None] * (b2 - a2)), axis=1).max()) <= SELBE_M   # Abstand zur GERADEN: Verlaengerung derselben Kante


def verfeinern(V, A, B, i, schritte=(0.08, 0.04, 0.02, 0.01), gewicht=None, gegen_letzte=2):
    """Enden der Hypothese i lokal verschieben (Gitter +-schritt je Achse, beide Enden), beste nach wert; Rueckgabe (a, b)."""
    a, b = A[i].copy(), B[i].copy(); o = np.array([[x, y, z] for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1)], float)
    for k_, h in enumerate(schritte):
        ia, ib = np.meshgrid(np.arange(27), np.arange(27), indexing="ij"); Aa = a + h * o[ia.ravel()]; Bb = b + h * o[ib.ravel()]
        S, An = stuetzung(V, Aa, Bb, gegen=k_ >= len(schritte) - gegen_letzte); g = np.ones(len(V)) if gewicht is None else gewicht
        w = ((S * (An - 0.5)) * g).sum(1); k = int(np.argmax(w)); a, b = Aa[k], Bb[k]
    return a, b


def _waehlen(A, B, Bw, ausser=(), maxn=MAX_VERSUCHE):
    o = np.argsort(-Bw["wert"]); aus = []
    for i in o:
        if not Bw["ok"][i]: continue
        if any(_gleich(A[i], B[i], a_, b_) or _selbe_kante(A[i], B[i], a_, b_) for a_, b_ in list(ausser) + [(A[j], B[j]) for j in aus]): continue
        aus.append(int(i))
        if len(aus) >= maxn: break
    return aus


def streuung(V, a, b, rng):
    """Bootstrap ueber die Fotos (BOOT x Ziehen mit Zuruecklegen): je Wiederholung die Enden neu verfeinern (gewichtete Stuetzung) -> Std der Mitte (x, y, z)
    und der Endhoehen = wie gut die Fotos die Lage hergeben (nicht das Ankerraster)."""
    M_, ZA = [], []
    for _ in range(BOOT):
        w = np.bincount(rng.integers(0, len(V), len(V)), minlength=len(V)).astype(float)
        a_, b_ = verfeinern(V, a[None], b[None], 0, schritte=(0.04, 0.02, 0.01), gewicht=w, gegen_letzte=3); M_.append(0.5 * (a_ + b_)); ZA.append([a_[2], b_[2]])
    M_ = np.array(M_); ZA = np.array(ZA)
    return dict(boot=BOOT, std_mitte=[round(float(x), 3) for x in M_.std(0)], std_z_enden=[round(float(x), 3) for x in ZA.std(0)],
                z_mitte_p10_p90=[round(float(np.percentile(M_[:, 2], 10)), 3), round(float(np.percentile(M_[:, 2], 90)), 3)])


def kandidaten_stufe1(O, P):
    i, j = np.triu_indices(len(P), 1); L = np.linalg.norm(P[i] - P[j], axis=1); m = L >= L_MIN; i, j = i[m], j[m]
    la = np.concatenate([luft_anteil(O, P[i[s:s + 50000]], P[j[s:s + 50000]]) for s in range(0, len(i), 50000)]) if len(i) else np.zeros(0)
    m = la >= LUFT_ANTEIL; return P[i[m]], P[j[m]]


def kandidaten_stufe2(P, enden, L_max):
    A, B = [], []
    for e in enden:
        d = np.linalg.norm(P - e, axis=1); m = (d >= L_MIN) & (d <= L_max)
        A.append(np.repeat(e[None], m.sum(), 0)); B.append(P[m])
    return (np.vstack(A), np.vstack(B)) if A else (np.zeros((0, 3)), np.zeros((0, 3)))


def _vor(V, A, B, n_vor=24, behalten=3000):
    """Vorauswahl mit <= n_vor Ansichten (ueber den Blickwinkel verteilt), damit die volle Bewertung klein bleibt."""
    if len(A) <= behalten: return A, B
    o = np.argsort([a["az"] for a in V]); sub = [V[k] for k in o[np.linspace(0, len(o) - 1, min(n_vor, len(o))).astype(int)]]
    w = np.concatenate([(lambda s, a: (a * s).sum(1))(*stuetzung(sub, A[k:k + 20000], B[k:k + 20000], gegen=False)) for k in range(0, len(A), 20000)])
    keep = np.argsort(-w)[:behalten]; return A[keep], B[keep]


def schnittwinkel(V, a, b, idx):
    """12.12.2026 (Zweig fleck-gestalt-1212, Auftrag 'Schnittwinkel pruefen'): groesster Winkel zwischen den SEHEBENEN (Kamerazentrum + Strecke a-b) der
    stuetzenden Fotos idx. Die Tiefe einer Kante ist nur bestimmt, wenn sich zwei Sehebenen unter einem Winkel schneiden: Kameras auf einer Geraden
    PARALLEL zur Kante (Strassenzug laengs eines Firsts) haben verschiedene Blickrichtungen (Gruppenschnitt besteht), aber dieselbe Sehebene -> Kante
    beliebig tief. -> Grad (0..90); fehlt das Kamerazentrum 'C' -> None (nicht pruefbar, kein Ausschluss)."""
    if len(idx) < 2 or any("C" not in V[k] for k in idx): return None
    a, b = np.asarray(a, float), np.asarray(b, float); N = []
    for k in idx:
        C = np.asarray(V[k]["C"], float); n = np.cross(a - C, b - C); l = np.linalg.norm(n)
        if l > 1e-9: N.append(n / l)
    if len(N) < 2: return 0.0
    N = np.array(N); c = np.abs(N @ N.T)
    return round(float(math.degrees(math.acos(min(1.0, float(c.min()))))), 2)


def _rueck(a, u, v, d):
    """Pixel (u, v) mit Kamera-z d der Ansicht a -> 3D-Punkt im Modellrahmen (Umkehrung von _projiz)."""
    Xc = np.stack([(u - a["cx"]) / a["f"] * d, (v - a["cy"]) / a["f"] * d, d], -1)
    return (Xc - a["t"]) @ a["R"] - a["rv"]


def textur_probe(V, a, b, idx):
    """13.12.2026 (fleck-gestalt-1212, Ursache Schein-Koerper test_luecken_nullkontrolle): FLAECHEN-ERKLAERUNG einer Strecke in der Luft.
    Die stuetzende Fotokante in Ansicht k kann statt von der Strecke von der MODELLFLAECHE DAHINTER stammen (Fuge, Quaderkante, Farbgrenze): Proben der
    Strecke, die in k deutlich VOR der Flaeche liegen (z < Flaechen-z - LUFT_M), werden auf die Flaeche zurueckprojiziert (Punkt Y_k AUF der Wand) und in
    jede andere stuetzende Ansicht j projiziert. Liegt dort (sichtbar, richtungstreu, minus Gegenprobe +-VERSATZ_PX) ebenfalls eine Fotokante, ist die
    Kante eine Linie AUF der Flaeche - Textur, die von zwei nahen Blickrichtungen gesehen eine Luftstrecke vortaeuscht. Eine echte Luftkante (First vor
    der Wand) landet auf der Wand an Stellen, die Ansicht j nicht als Kante sieht. AUFLOESBAR ist ein Paar nur, wenn Luftprobe und Flaechenpunkt in j
    mindestens PARALLAXE_MIN_PX auseinander liegen; sonst kann j Luft und Flaeche nicht trennen (Strecke dicht vor der Wand, kleine Basis).
    -> (anteil 0..1 Median ueber die aufloesbaren Paare oder None, n_aufloesbar, n_paare_mit_luft)."""
    a, b = np.asarray(a, float), np.asarray(b, float); X = a + np.linspace(0.05, 0.95, N_PROBE)[:, None] * (b - a); werte = []; n_luft = 0
    idx = list(idx)
    for k in idx:
        A_ = V[k]; u, v, z = _projiz(A_["R"], A_["t"], A_["rv"], A_["f"], A_["cx"], A_["cy"], X)
        ok = (z > 0.1) & (u >= 0) & (v >= 0) & (u < A_["w"]) & (v < A_["h"])
        pu = np.clip(np.nan_to_num(u).astype(np.int64), 0, A_["w"] - 1); pv = np.clip(np.nan_to_num(v).astype(np.int64), 0, A_["h"] - 1)
        d = A_["depth"][pv, pu]; luft = ok & np.isfinite(d) & (z < d - LUFT_M)
        if luft.sum() < 3: continue
        Y = _rueck(A_, u[luft], v[luft], d[luft])
        for j in idx:
            if j == k: continue
            B_ = V[j]; uj, vj, zj = _projiz(B_["R"], B_["t"], B_["rv"], B_["f"], B_["cx"], B_["cy"], Y)
            okj = (zj > 0.1) & (uj >= 0) & (vj >= 0) & (uj < B_["w"]) & (vj < B_["h"])
            qu = np.clip(np.nan_to_num(uj).astype(np.int64), 0, B_["w"] - 1); qv = np.clip(np.nan_to_num(vj).astype(np.int64), 0, B_["h"] - 1)
            dj = B_["depth"][qv, qu]; sicht = okj & np.isfinite(dj) & (np.abs(zj - dj) <= np.maximum(0.1, 0.01 * zj))
            if sicht.sum() < 3: continue
            n_luft += 1                                                        # Paar mit Luftproben: trennt es Luft und Flaeche ueberhaupt?
            ux, vx, _ = _projiz(B_["R"], B_["t"], B_["rv"], B_["f"], B_["cx"], B_["cy"], X[luft])
            auf = sicht & (np.hypot(ux - uj, vx - vj) >= PARALLAXE_MIN_PX)      # je Probe: Luft und Flaeche in j getrennt (Proben dicht an der Wand nie)
            if auf.sum() < 3: continue
            ia, ib = np.nonzero(sicht)[0][[0, -1]]; du, dv = uj[ib] - uj[ia], vj[ib] - vj[ia]; l2 = math.hypot(du, dv)
            if l2 < 3: continue
            bn = int((math.degrees(math.atan2(du, -dv)) % 180.0) // (180.0 / NB)) % NB; nu, nv = -dv / l2, du / l2
            def tr(px, py):
                ru = np.clip(np.nan_to_num(px).astype(np.int64), 0, B_["w"] - 1); rv_ = np.clip(np.nan_to_num(py).astype(np.int64), 0, B_["h"] - 1)
                return (B_["dF"][bn, rv_, ru] <= TOL_PX) & auf
            neben = min(tr(uj + VERSATZ_PX * nu, vj + VERSATZ_PX * nv).sum(), tr(uj - VERSATZ_PX * nu, vj - VERSATZ_PX * nv).sum())
            werte.append(max(0.0, (tr(uj, vj).sum() - neben) / auf.sum()))
    return (round(float(np.median(werte)), 3) if werte else None), len(werte), n_luft


PARALLAXE_MIN_PX = VERSATZ_PX + 2 * TOL_PX   # Luft- und Flaechen-Hypothese getrennt: Abstand > Gegenprobe-Versatz + Toleranz beider Linien (= 10 px)
PAARE_MIN = FOTOS_MIN - 1                     # so viele aufloesbare Paare braucht eine Luftstrecke (Mehrfoto: 3 Fotos = 2 Paare je Referenz) UND die
                                              # Mehrheit (QUOTE_MIN) aller Paare mit Luftproben (Nullkontrolle 13.12.: Schein 3 bzw. 2 aufloesbare Paare, echtes Dach 141)
TEXTUR_MAX = 0.5          # Flaechen-Erklaerung (textur_probe) in der Mehrheit der Proben = Linie auf der Flaeche, keine Luftkante (= QUOTE_MIN, Mehrheit)
SCHNITT_MIN_GRAD = 8.0   # Sehebenen der stuetzenden Fotos muessen sich mindestens so steil schneiden (Klasse B, schwellen_register; Beleg Test S1)


def segment_info(V, a, b, stufe, rng):
    """Verfeinerte Kante (a, b) neu bewerten; None, wenn sie nach dem Verfeinern das Annahme-Kriterium nicht mehr erfuellt."""
    S, An = stuetzung(V, a[None], b[None]); Bw = bewerten(S, An, V)
    if not Bw["ok"][0]: return None
    sw = schnittwinkel(V, a, b, np.nonzero(Bw["st"][0])[0])
    if sw is not None and sw < SCHNITT_MIN_GRAD: return None
    # nur Stufe 1 (Bruecke DURCH die Luft): Stufe-2-Kanten haengen an einer angenommenen Bruecke und duerfen AUF einer Flaeche liegen
    # (Anschlusslinie Dach/Wand, test_verbindung_kanten K1a) - dort waere die Flaechen-Erklaerung keine Widerlegung
    tx, n_tx, n_luft = textur_probe(V, a, b, np.nonzero(Bw["st"][0])[0]) if stufe == 1 else (None, 0, 0)
    if n_luft and n_tx < max(PAARE_MIN, QUOTE_MIN * n_luft): return None                                # Luftstrecke, deren Tiefe vor der Flaeche kein Fotopaar aufloest
    if tx is not None and tx >= TEXTUR_MAX: return None
    K = gruppen_konsens(V, a, b) if ANNAHME == "gruppen" else None
    if K is not None and not K["ok"]: return None
    st = Bw["st"][0]; vis = np.nonzero(st)[0]; g = gruppen(np.array([V[k]["blick"] for k in vis]))
    return dict(stufe=stufe, a=[round(float(x), 3) for x in a], b=[round(float(x), 3) for x in b], laenge_m=round(float(np.linalg.norm(a - b)), 3),
                n_sicht=int(Bw["n_sicht"][0]), n_stuetz=int(Bw["n_stuetz"][0]), n_wider=int(Bw["n_wider"][0]), quote=round(float(Bw["quote"][0]), 3),
                n_gruppen=int(Bw["n_gruppen"][0]), schnittwinkel_grad=sw, textur_anteil=tx, textur_paare=n_tx, fotos=[V[k]["nr"] for k in vis],
                gruppen_az_el=[[round(float(np.median([V[vis[m]]["az"] for m in range(len(vis)) if g[m] == gg])), 1),
                                round(float(np.median([V[vis[m]]["el"] for m in range(len(vis)) if g[m] == gg])), 1)] for gg in sorted(set(g.tolist()))],
                streuung=streuung(V, a, b, rng), gruppen_lage=gruppen_lage(V, a, b), **({"konsens": K} if K is not None else {}))


def _annehmen(V, A, B, sel, stufe, rng, O=None, verworfen=None):
    """verworfen: Liste, in die je abgelehnter Versuch Grund + verfeinerte Lage + Zaehlung geschrieben wird (nie still scheitern)."""
    out = []
    for i in sel:
        if len(out) >= MAX_KANTEN: break
        a, b = verfeinern(V, A, B, i)
        # Bruecke muss nach dem Verfeinern noch durch LUFT gehen: eine Linie, die auf eine Modellflaeche gerutscht ist, ist Flaechentextur (Fugen,
        # Quaderreihen - Test K1T2 Nullkontrolle mit Quadertextur), keine Verbindung
        grund = None
        if stufe == 1 and O is not None:
            la = float(luft_anteil(O, a[None], b[None])[0])
            if la < LUFT_ANTEIL: grund = f"luft {la:.2f}"
        si = segment_info(V, a, b, stufe, rng) if grund is None else None
        if grund is None and si is None:
            S, An = stuetzung(V, a[None], b[None]); Bw = bewerten(S, An, V)
            grund = (f"mit Gegenprobe {int(Bw['n_stuetz'][0])}/{int(Bw['n_sicht'][0])} Fotos, quote {float(Bw['quote'][0]):.2f}, "
                     f"{int(Bw['n_gruppen'][0])} Gruppen")
            sw = schnittwinkel(V, a, b, np.nonzero(Bw["st"][0])[0]) if Bw["ok"][0] else None
            if sw is not None and sw < SCHNITT_MIN_GRAD: grund += f", Schnittwinkel der Sehebenen {sw} Grad < {SCHNITT_MIN_GRAD} (Tiefe unbestimmt)"
            tx, n_tx, n_luft = textur_probe(V, a, b, np.nonzero(Bw["st"][0])[0]) if Bw["ok"][0] and stufe == 1 else (None, 0, 0)
            if n_luft and n_tx < max(PAARE_MIN, QUOTE_MIN * n_luft): grund += f", Tiefe vor der Flaeche nicht aufloesbar ({n_tx} von {n_luft} Fotopaaren trennen Luft und Flaeche um >= {PARALLAXE_MIN_PX:.0f} px)"
            elif tx is not None and tx >= TEXTUR_MAX: grund += f", Flaechen-Erklaerung {tx} >= {TEXTUR_MAX} ({n_tx} Paare: Linie AUF der Flaeche dahinter, Textur)"
            if ANNAHME == "gruppen" and Bw["ok"][0]:
                K = gruppen_konsens(V, a, b); grund += f", Konsens {K['n_konsens']} von {K['n_tragend']} tragenden Gruppen"
        if grund is not None:
            if verworfen is not None and len(verworfen) < 12:
                verworfen.append(dict(stufe=stufe, a=a.round(3).tolist(), b=b.round(3).tolist(), grund=grund))
            continue
        if not any(_selbe_kante(a, b, np.array(o["a"]), np.array(o["b"])) for o in out): out.append(si)
    return out


def erkennen(mesh, kasten, V, log=print):
    """Kern: Kanten der fehlenden Verbindung in der Kiste. V = Ansichten (ansicht()). -> dict(segmente, info)."""
    t0 = time.time(); O = Oberflaeche(mesh, kasten); P, _ = O.anker(); rng = np.random.default_rng(0)
    n0 = len(V); V, zg = zeugen_filtern(V)                                  # Messfehler-Zeugen raus, BEVOR Quote/Gruppenschnitt zaehlen
    info = dict(anker=int(len(P)), ansichten=len(V), ansichten_vor_zeugenfilter=n0, zeugen=zg)
    if len(V) < FOTOS_MIN: return dict(segmente=[], info=dict(info, grund=f"nur {len(V)} Fotos sehen die Kiste"))
    A, B = kandidaten_stufe1(O, P); info["bruecken_kandidaten"] = int(len(A)); log(f"  Stufe 1: {len(P)} Anker, {len(A)} Brueckenkandidaten ({time.time() - t0:.0f} s)")
    A, B = _vor(V, A, B); S, An = stuetzung(V, A, B, gegen=False); Bw = bewerten(S, An, V); sel = _waehlen(A, B, Bw)
    info["stufe1_ok"] = int(Bw["ok"].sum()); info["verworfen"] = []; seg = _annehmen(V, A, B, sel, 1, rng, O, info["verworfen"])
    for v_ in info["verworfen"][:5]: log(f"  verworfen: {v_}")
    bester = int(np.argmax(Bw["wert"])) if len(A) else None
    if bester is not None: info["stufe1_beste"] = dict(a=A[bester].round(3).tolist(), b=B[bester].round(3).tolist(), n_stuetz=int(Bw["n_stuetz"][bester]),
                                                       n_sicht=int(Bw["n_sicht"][bester]), n_gruppen=int(Bw["n_gruppen"][bester]), ok=bool(Bw["ok"][bester]))
    if bester is not None and not seg:        # auch ohne Annahme: wo sehen die einzelnen Blickgruppen die beste Bruecke? (Hoehe je Gruppe)
        a_, b_ = verfeinern(V, A, B, bester); info["stufe1_beste_verfeinert"] = dict(a=a_.round(3).tolist(), b=b_.round(3).tolist(),
                                                                                         gruppen_lage=gruppen_lage(V, a_, b_))
        log(f"  beste Bruecke verfeinert: {info['stufe1_beste_verfeinert']}")
    log(f"  Stufe 1: {len(seg)} Bruecken angenommen ({info['stufe1_ok']} Hypothesen ok, {time.time() - t0:.0f} s)")
    if seg:
        par = [(np.array(o["a"]), np.array(o["b"])) for o in seg]
        enden = np.vstack([np.vstack(p_) for p_ in par]); A2, B2 = kandidaten_stufe2(P, enden, float(np.linalg.norm(kasten[1] - kasten[0])) / 2)
        A2, B2 = _vor(V, A2, B2); S2, An2 = stuetzung(V, A2, B2, gegen=False); Bw2 = bewerten(S2, An2, V)
        for j in np.nonzero(Bw2["ok"])[0]:                                  # nicht laengs einer Bruecke (Teilstueck derselben Kante)
            d2 = B2[j] - A2[j]; d2 /= np.linalg.norm(d2)
            if any(abs(float(d2 @ ((b_ - a_) / np.linalg.norm(b_ - a_)))) > math.cos(math.radians(20)) for a_, b_ in par): Bw2["ok"][j] = False
        sel2 = _waehlen(A2, B2, Bw2, ausser=par); info["stufe2_ok"] = int(Bw2["ok"].sum())
        seg += [o for o in _annehmen(V, A2, B2, sel2, 2, rng) if not any(_selbe_kante(np.array(o["a"]), np.array(o["b"]), a_, b_) for a_, b_ in par)]
        log(f"  Stufe 2: {sum(o["stufe"] == 2 for o in seg)} angeschlossene Kanten (von {len(sel2)} Versuchen) ({time.time() - t0:.0f} s)")
    for s_ in seg:                                                           # Anbinde-Regel: beide Enden <= ANBINDEN_M an einer Koerperflaeche
        d, _ = O.abstand(np.array([s_["a"], s_["b"]])); s_["anbindung_m"] = [round(float(x), 3) for x in d]; s_["angebunden"] = bool((d <= ANBINDEN_M).all())
    seg = [s_ for s_ in seg if s_["angebunden"]]
    info["laufzeit_s"] = round(time.time() - t0, 1)
    return dict(segmente=seg, info=info)


# ---------------------------------------------------------------- Fotoauftrag, Rueckprojektion, Bild
FOTO_FLAECHE_COS = 0.25   # Fotoauftrag: getroffene Flaeche mindestens so frontal (cos Normale/Blick; 0,25 = ~15 Grad ueber der Flaeche), sonst streifend/von hinten


def im_koerper(mesh, ray, C):
    """Punkt im Modell? Sechs Achsenstrahlen; erster Treffer von HINTEN (Normale in Strahlrichtung) = innen. Mehrheit der sechs (ein offenes/inneres
    Flaechenstueck taeuscht einen Strahl, nicht vier). Kein Treffer = Richtung ins Freie. Braucht kein wasserdichtes Netz (mesh.contains schon)."""
    D = np.vstack([np.eye(3), -np.eye(3)]); loc, iray, tri = ray.intersects_location(np.repeat(np.asarray(C, float)[None], 6, 0), D, multiple_hits=False)
    hinten = sum(1 for r_, t_ in zip(iray, tri) if float(np.asarray(mesh.face_normals[int(t_)]) @ D[int(r_)]) > 0)
    # Hohles Modell (Turm aus Wandschalen, innen Luft - Echtlauf 09.12.: Turmmitte galt sonst als frei): eingeschlossen, wenn die Strahlen +-x, +-y, +z
    # ALLE auf Modell treffen (ein Standpunkt im Freien sieht mindestens nach oben oder zur Seite ins Leere; -z zaehlt nicht, Boden kann im Modell sein)
    zu = set(int(r_) for r_ in iray) >= {0, 1, 2, 3, 4}
    return hinten >= 4 or zu


def fotoauftrag(mesh, kasten, V, segmente, ray=None):
    """Konkreter Standpunkt fuer neue Fotos: Blickrichtung mit freier Sicht auf die Kistenmitte (Strahl trifft das Modell nicht vor der Kiste), die am
    weitesten von den vorhandenen sehenden Gruppen entfernt liegt; Abstand 3 x Kistendiagonale, Hoehenwinkel 20 / 40 Grad."""
    mitte = kasten.mean(0); dg = float(np.linalg.norm(kasten[1] - kasten[0])); vorh = np.array([a["blick"] for a in V]) if V else np.zeros((0, 3))
    if ray is None:
        from trimesh.ray.ray_pyembree import RayMeshIntersector; ray = RayMeshIntersector(mesh)
    best = None
    for el in (20.0, 40.0):
        for az in range(0, 360, 15):
            d = np.array([math.cos(math.radians(el)) * math.cos(math.radians(az)), math.cos(math.radians(el)) * math.sin(math.radians(az)), math.sin(math.radians(el))])
            C = mitte + 3 * dg * d; loc, _, tri = ray.intersects_location([C], [-d], multiple_hits=False)
            if len(loc) and np.linalg.norm(loc[0] - C) < 3 * dg - 0.5 * dg: continue            # Verdecker vor der Kiste
            # 08.12.2026 (verbindung-stufe-1208): erster Treffer von HINTEN (Flaechennormale zeigt vom Standpunkt weg) = Standpunkt im Koerper bzw. hinter
            # der Wand, auf der die Kistenmitte liegt (Treppendach: Standpunkt x -2,2 y 9,8 lag IM Turm) -> kein Standpunkt
            if len(loc) and float(mesh.face_normals[int(tri[0])] @ d) < FOTO_FLAECHE_COS: continue   # ... oder streifend (< ~15 Grad auf die Flaeche)
            if C[2] < 0 or im_koerper(mesh, ray, C): continue                  # Echtlauf 09.12.: x -2,6 y 9,8 z 23 IM Turm trotz Vorderseiten-Treffer (innere Flaechen)
            ab = float(np.degrees(np.arccos(np.clip(vorh @ d, -1, 1))).min()) if len(vorh) else 180.0
            if best is None or ab > best[0]: best = (ab, az, el, C)
    if best is None: return "keine freie Blickrichtung auf die Kiste gefunden (Modell verdeckt ringsum) - Fotos aus Obergeschoss/Drohne noetig"
    ab, az, el, C = best
    return (f"Fotoauftrag Verbindung bei ({mitte[0]:.1f}, {mitte[1]:.1f}, {mitte[2]:.1f}): >= {FOTOS_MIN} scharfe Fotos aus Blickrichtung Azimut {az} Grad (Modellrahmen, "
            f"0 = +x), Hoehenwinkel {el:.0f} Grad = Standpunkt etwa x {C[0]:.1f} y {C[1]:.1f} Hoehe z {C[2]:.1f} m, Blick auf die Kistenmitte; "
            f"{ab:.0f} Grad von allen {len(V)} vorhandenen Ansichten entfernt; dazu je 2 Fotos +-30 Grad daneben (Gruppenschnitt). Gefunden: {len(segmente)} Kante(n).")


def kanten_f1(V, mesh_rv_fn, tol=2):
    """Rueckprojektion: je Ansicht Kanten-F1 (Fotokanten Ef gegen Modellkanten des Netzes) im Kistenausschnitt; Mittel. mesh_rv_fn(rv) -> (ray, mesh)."""
    import abweichungsfinder as AF
    F = []
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * tol + 1, 2 * tol + 1))
    for a in V:
        ray_, m_ = mesh_rv_fn(a["rv"]); h, w = a["h"], a["w"]; f, cx, cy, R, t = a["f"], a["cx"], a["cy"], a["R"], a["t"]
        uu, vv = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5); dc = np.stack([(uu - cx) / f, (vv - cy) / f, np.ones_like(uu)], -1).reshape(-1, 3)
        dw = dc @ R; dw /= np.linalg.norm(dw, axis=1, keepdims=True); C = -R.T @ t
        fid = ray_.intersects_first(np.broadcast_to(C, dw.shape).copy(), dw).reshape(h, w); hit = fid >= 0
        Fn = np.asarray(m_.face_normals); V0 = np.asarray(m_.triangles[:, 0]); fh = fid[hit]; Dh = dw.reshape(h, w, 3)[hit]; nn = Fn[fh]
        den = (Dh * nn).sum(1); den[np.abs(den) < 1e-9] = 1e-9; tw = ((V0[fh] - C) * nn).sum(1) / den; dcz = dc.reshape(h, w, 3)[hit]
        depth = np.full((h, w), np.nan, np.float32); depth[hit] = tw * dcz[:, 2] / np.linalg.norm(dcz, axis=1)
        nrm = np.zeros((h, w, 3), np.float32); nrm[hit] = nn * -np.sign(den)[:, None]
        ms, mi, mw = AF.modellkanten(hit, depth, nrm); Em = ms | mi; Ef = a["Ef"]
        if not Ef.any() or not Em.any(): F.append(float("nan")); continue
        rc = (Ef & cv2.dilate(Em.astype(np.uint8), ker).astype(bool)).sum() / Ef.sum(); pr = (Em & cv2.dilate(Ef.astype(np.uint8), ker).astype(bool)).sum() / Em.sum()
        F.append(2 * rc * pr / max(rc + pr, 1e-9))
    F = np.array(F, float); return (float(np.nanmean(F)) if np.isfinite(F).any() else float("nan")), int(np.isfinite(F).sum()), F


def schliessen(mesh, kasten, V, seg):
    """Baustein + Rueckprojektions-Tor: bauteile.verbindung_aus_kanten; gebaut nur, wenn der Kanten-F1 in der Kiste mit Verbindung >= ohne.
    -> (trimesh | None, Beleg mit rueckprojektion / fotoauftrag)."""
    import trimesh, bauteile as BT
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    V, _ = zeugen_filtern(V)                                                  # Rueckprojektions-Tor nur mit Zeugen (versetzte Kamera misst daneben)
    teil, beleg = BT.verbindung_aus_kanten(seg, mesh_abstand=Oberflaeche(mesh, kasten).abstand); tm = None
    if teil is not None:
        tm = trimesh.Trimesh(*BT.manifold_netz(teil)); neu = trimesh.util.concatenate([mesh, tm]); cache = {}
        def fn(m, key):
            def f(rv):
                k = (key, tuple(np.round(np.asarray(rv, float), 6)))
                if k not in cache:
                    m_ = m.copy(); m_.apply_translation(np.asarray(k[1])); cache[k] = (RayMeshIntersector(m_), m_)
                return cache[k]
            return f
        f0, nv, F0 = kanten_f1(V, fn(mesh, "alt")); f1, _, F1 = kanten_f1(V, fn(neu, "neu"))
        d = F1 - F0; m = np.isfinite(d) & (np.abs(d) > 1e-4); besser = int((d[m] > 0).sum()); n_ = int(m.sum())
        # MEHRHEIT DER FOTOS (wie gestalt_quelle.MEHRHEIT_SEHEND): Mittel besser UND in der Mehrheit der Fotos, deren Bild sich aendert, besser.
        # Echtlauf 3 (Schwabentor): Mittel +0,004 aus wenigen Videobildern, im Foto 047 lag die Kante auf Mauerwerk/Fahrdraht.
        tor = bool(f1 > f0 and n_ > 0 and besser >= TOR_MEHRHEIT * n_)
        beleg["rueckprojektion"] = dict(f1_ohne=round(f0, 4), f1_mit=round(f1, 4), ansichten=nv, fotos_besser=besser, fotos_geaendert=n_, tor=tor)
        # 08.12.2026 (freiraum-tor-1208): UND Freiraum aus Sehstrahlen - Kanten-F1 allein liess einen Schein-Koerper aus Texturlinien durch (N3)
        if tor and FREIRAUM_UND:
            import sehstrahl_freiraum as SF
            tor, beleg["freiraum"] = SF.und_tor(tor, tm, V)
            if not tor:
                beleg.update(ergebnis="nicht_gebaut", rolle="nicht_gebaut", grund=f"Freiraum-Tor: {beleg['freiraum'].get('grund')}"); tm = None
        if not tor and tm is not None:
            beleg.update(ergebnis="nicht_gebaut", rolle="nicht_gebaut",
                         grund=f"Rueckprojektions-Tor: Kanten-F1 mit {f1:.4f} gegen ohne {f0:.4f}, besser in {besser} von {n_} Fotos (< Mehrheit oder Mittel nicht besser)"); tm = None
    if tm is None: beleg["fotoauftrag"] = fotoauftrag(mesh, kasten, V, seg)
    return tm, beleg


def ueberlagerung(k, bild, mesh, kasten, segmente, pfad, titel=""):
    """Foto (Ausschnitt um die Kiste, 2x Rand) mit roten Modellkanten (Netz inkl. Verbindung) und gruenen gefundenen Fotokanten-Segmenten."""
    import abweichungsfinder as AF
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    rv = np.asarray(k.get("rahmen_verschiebung") or [0, 0, 0], float); m_ = mesh.copy(); m_.apply_translation(rv)
    gross = np.vstack([kasten.mean(0) - (kasten[1] - kasten[0]), kasten.mean(0) + (kasten[1] - kasten[0])])
    alt = BOX_PX
    globals()["BOX_PX"] = 700
    try: a, grund = ansicht("bild", k, bild, RayMeshIntersector(m_), m_, gross)
    finally: globals()["BOX_PX"] = alt
    if a is None: return grund
    im = cv2.imread(bild) if isinstance(bild, str) else bild
    s = a["s"]; W, H = int(round(im.shape[1] * s)), int(round(im.shape[0] * s)); im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA) if s < 1 else im.copy()
    k1 = float(k.get("k1") or 0)
    if k1:
        Km = np.array([[a["f"], 0, a["cx"] + a["ox"]], [0, a["f"], a["cy"] + a["oy"]], [0, 0, 1.0]]); im = cv2.undistort(im, Km, np.array([k1, 0, 0, 0], float), None, Km)
    im = im[a["oy"]:a["oy"] + a["h"], a["ox"]:a["ox"] + a["w"]].copy()
    rot = a["Em"]; im[rot] = (0, 0, 255)
    for s_ in segmente:
        u, v, _ = _projiz(a["R"], a["t"], a["rv"], a["f"], a["cx"], a["cy"], np.array([s_["a"], s_["b"]]))
        cv2.line(im, (int(u[0]), int(v[0])), (int(u[1]), int(v[1])), {1: (0, 255, 0), 2: (0, 255, 255)}.get(s_.get("stufe"), (255, 0, 255)), 2)
    cv2.putText(im, titel[:90], (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2); cv2.putText(im, titel[:90], (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.imwrite(pfad, im); return pfad


def kameras_laden(objp, obj, root, alle):
    """Kameras fuer den Echtlauf: alle registrierten (flaeche_ortho.kameras_laden) oder Finder-Klasse 'gut' (fotokanten_tor.kameras_waehlen)."""
    import fotokanten_tor as FK
    if alle:
        import flaeche_ortho as FO
        _, KL = FO.kameras_laden(objp); kams = []
        for nr, (c, pf) in KL.items():
            c = dict(c); c.setdefault("bild", [2 * float(c["cx"]), 2 * float(c["cy"])])
            R, _ = cv2.Rodrigues(np.array(c["rvec"], float)); C = -R.T @ np.array(c["t"], float)
            kams.append(dict(nr=nr, k=c, foto=pf, R=R, C=C, az=math.degrees(math.atan2(C[1], C[0])) % 360))
        return kams, len(kams)
    return FK.kameras_waehlen(objp, obj, root, 100000)


def ray_cache(mesh):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    rays = {}
    def ray_fuer(rv, m=mesh, cache=rays):
        key = tuple(np.round(np.asarray(rv, float), 6))
        if key not in cache:
            m_ = m.copy(); m_.apply_translation(np.asarray(key)); cache[key] = (RayMeshIntersector(m_), m_)
        return cache[key]
    return rays, ray_fuer


def ansichten_fuer(mesh, kams, kasten, ray_fuer, quelle_max=QUELLE_MAX, max_ansichten=MAX_ANSICHTEN, log=print):
    """Ansichten einer Kiste: Kiste gross genug im Bild, freie Sicht auf die Kistenmitte, je Quelle <= quelle_max, ueber den Azimut verteilt.
    -> (V, statistik, vor, frei, abgelehnt)."""
    # Kisten-Sichtbarkeit (kiste_sichtbar): Kiste gross genug + vorne + fein genug aufgeloest (px/m) + Mittelpunktstrahl frei
    vor, frei, nicht = [], [], {}
    for c in kams:
        ray_, _ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0])
        ok, grund, gr, pm = kiste_sichtbar(c["k"], kasten, ray_, px_min=PX_JE_M_MIN if ZEUGEN_FILTER else 0.0)   # aus = alter Stand (ohne px/m)
        if ok or grund == "Mittelpunktstrahl verdeckt" or grund.startswith("zu grob"): vor.append((c, gr))
        if ok: frei.append((c, gr))
        else: g_ = grund.split(" (")[0]; nicht[g_] = nicht.get(g_, 0) + 1
    log(f"Kameras: {len(kams)}, {len(vor)} sehen die Kiste gross genug; davon sichtbar (px/m, freie Sicht): {len(frei)}; nicht: {nicht}")
    stat = kamera_statistik(kams, vor, frei, kasten); log("KAMERAS " + json.dumps(stat, ensure_ascii=False))
    frei = je_quelle(frei, kasten, quelle_max)
    frei.sort(key=lambda cg: cg[0]["az"])
    if len(frei) > max_ansichten:
        frei = [frei[i] for i in np.linspace(0, len(frei) - 1, max_ansichten).astype(int)]
    log(f"  nach Quellen-Grenze ({quelle_max} je Quelle): {len(frei)} Ansichten")
    V, abgelehnt = [], {}
    for c, gr in frei:
        ray_, m_ = ray_fuer(c["k"].get("rahmen_verschiebung") or [0, 0, 0])
        v_, grund = ansicht(c["nr"], c["k"], c["foto"], ray_, m_, kasten, quelle=c["foto"])
        if v_ is None: abgelehnt[grund] = abgelehnt.get(grund, 0) + 1
        else: V.append(v_)
    V, zg = zeugen_filtern(V); stat["zeugen"] = zg; stat["kiste_nicht_sichtbar"] = nicht
    log(f"  Ansichten vorbereitet: {len(V)} (abgelehnt {abgelehnt}; Zeugenfilter {zg})")
    return V, stat, vor, frei, abgelehnt


# ---------------------------------------------------------------- Echtlauf
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--abweichungen", required=True)
    ap.add_argument("--fleck", required=True, help="x,y,z: naechster Befund (fehlt_kante/versetzt/fehlt_umriss/umriss_innen) als Ausloeser")
    ap.add_argument("--rand", type=float, default=1.2); ap.add_argument("--aus", required=True); ap.add_argument("--root")
    ap.add_argument("--bilder", default="", help="Fotonummern (Teilstring) fuer Kantenueberlagerungen, Komma")
    ap.add_argument("--max_ansichten", type=int, default=MAX_ANSICHTEN)
    ap.add_argument("--alle_kameras", action="store_true", help="ALLE registrierten Kameras (flaeche_ortho.kameras_laden wie die Kranzstufe, inkl. Handy/"
                    "eigen ohne sfm_guete-Klasse) statt nur Finder-Klasse 'gut' (Koordinator 08.12.: 452 statt 1319, Hoehenwinkel fehlten)")
    ap.add_argument("--quelle_max", type=int, default=QUELLE_MAX, help="hoechstens so viele Ansichten je Quelle (Video/Handy-Tag/Serie)")
    ap.add_argument("--bilder_auto", type=int, default=0, help="zusaetzlich so viele Ueberlagerungsbilder aus verschiedenen Quellen, ueber den Hoehenwinkel verteilt")
    ap.add_argument("--modell_modus", default=None, choices=("pauschal", "fein", "aus"), help="Streichung erklaerter Fotokanten (Standard MODELL_MODUS)")
    ap.add_argument("--annahme", default=None, choices=("quote", "gruppen"), help="Annahmeregel (Standard ANNAHME)")
    ap.add_argument("--pruefen", default="", help="Diagnose statt Suche: Strecken 'x,y,z,x,y,z;...' je Foto mit/ohne Textur-Gegenprobe bewerten")
    a = ap.parse_args(argv)
    if a.modell_modus: globals()["MODELL_MODUS"] = a.modell_modus
    if a.annahme: globals()["ANNAHME"] = a.annahme
    import trimesh, fotokanten_tor as FK, bauteile as BT
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp)); od = os.path.dirname(objp); root = a.root or os.path.dirname(os.path.dirname(od))
    os.makedirs(a.aus, exist_ok=True)
    mesh = FK.stl_laden(a.stl, obj.get("stl_massstab", 87) / 1000.0)
    if obj.get("zentrierung", "huelle") == "huelle":
        c = mesh.bounds.mean(0); mesh.apply_translation(-np.array([c[0], c[1], mesh.bounds[0, 2]]))
    ziel = np.array([float(x) for x in a.fleck.split(",")]); B_ = json.load(open(a.abweichungen))["befunde"]
    B_ = [b for b in B_ if b["art"] in ("fehlt_kante", "versetzt", "fehlt_umriss", "umriss_innen")]
    fl = min(B_, key=lambda b: np.linalg.norm(np.array(b["mitte"]) - ziel)); kasten = kasten_aus_fleck(fl, a.rand)
    print(f"Ausloeser: {fl['art']} {fl['mitte']} S {fl['schwere']} Quote {fl.get('quote')} -> Kiste {kasten.round(2).tolist()}", flush=True)
    kams, n = kameras_laden(objp, obj, root, a.alle_kameras)
    rays, ray_fuer = ray_cache(mesh)
    V, stat, vor, frei, abgelehnt = ansichten_fuer(mesh, kams, kasten, ray_fuer, a.quelle_max, a.max_ansichten)
    if a.pruefen:
        for t_ in a.pruefen.split(";"):
            q = np.array([float(x) for x in t_.split(",")]); A_, B_ = q[None, :3], q[None, 3:]
            for g_ in (False, True):
                S, An = stuetzung(V, A_, B_, gegen=g_); Bw = bewerten(S, An, V); vis = np.nonzero(S[0])[0]
                gg = gruppen(np.array([V[k]["blick"] for k in vis])) if len(vis) else []
                je = {}
                for m, k in enumerate(vis): je.setdefault(int(gg[m]), []).append(float(An[0, k]))
                print(f"PRUEFEN {t_} gegen={g_}: sieht {int(Bw['n_sicht'][0])} stuetzt {int(Bw['n_stuetz'][0])} wider {int(Bw['n_wider'][0])} gruppen {int(Bw['n_gruppen'][0])} "
                      f"ok {bool(Bw['ok'][0])}; je Sehgruppe (az, el, n, Median-Stuetzung): "
                      f"{[(round(float(np.median([V[vis[m]]['az'] for m in range(len(vis)) if gg[m] == G])), 0), round(float(np.median([V[vis[m]]['el'] for m in range(len(vis)) if gg[m] == G])), 0), len(v_), round(float(np.median(v_)), 2)) for G, v_ in sorted(je.items())]}", flush=True)
        return 0
    E_ = erkennen(mesh, kasten, V); seg = E_["segmente"]
    erg = dict(werkzeug="verbindung_kanten.py", stl=a.stl, kamera_statistik=stat, alle_kameras=bool(a.alle_kameras), ausloeser=dict(art=fl["art"], mitte=fl["mitte"], schwere=fl["schwere"], quote=fl.get("quote")),
               kasten=kasten.round(3).tolist(), kameras_gut=n, kameras_kiste=len(vor), kameras_frei=len(frei), ansichten=len(V), abgelehnt=abgelehnt,
               segmente=seg, info=E_["info"])
    tm, beleg = schliessen(mesh, kasten, V, seg)
    erg["baustein"] = beleg; neu = mesh
    if tm is not None:
        tm.export(os.path.join(a.aus, "verbindung.stl")); neu = trimesh.util.concatenate([mesh, tm])
    print(f"Baustein: {beleg.get('ergebnis')} {beleg.get('grund', '')} {beleg.get('rueckprojektion', '')}", flush=True)
    if beleg.get("fotoauftrag"): print(beleg["fotoauftrag"], flush=True)
    json.dump(erg, open(os.path.join(a.aus, "verbindung.json"), "w"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps(dict(segmente=[(s_["stufe"], s_["a"], s_["b"], s_["n_stuetz"], s_["n_sicht"], s_["n_gruppen"], s_["streuung"].get("std_mitte")) for s_ in seg],
                          baustein=beleg.get("ergebnis"), info=E_["info"]), default=float), flush=True)
    wahl = [x for x in a.bilder.split(",") if x]
    if a.bilder_auto:                                                       # verschiedene Quellen, ueber den Hoehenwinkel verteilt (zuerst stuetzende Fotos)
        st = set(f for s_ in seg for f in s_["fotos"]); Vs = sorted(V, key=lambda v_: (v_["nr"] not in st, -v_["el"])); qs = set()
        kand = sorted([v_ for v_ in Vs], key=lambda v_: -v_["el"]); n_ = 0
        for ar in ("handy", "eigen", "commons", "video"):                     # je Art zuerst der steilste Blick (grosser Hoehenwinkel)
            vv = [v_ for v_ in V if art(v_["nr"]) == ar and v_["nr"] not in wahl and quelle_von(v_["nr"]) not in qs]
            if vv and n_ < a.bilder_auto:
                v_ = max(vv, key=lambda v_: abs(v_["el"])); qs.add(quelle_von(v_["nr"])); wahl.append(v_["nr"]); n_ += 1
        for q_ in np.linspace(0, len(kand) - 1, max(1, 4 * a.bilder_auto)).astype(int) if kand else []:
            v_ = kand[q_]
            if quelle_von(v_["nr"]) in qs or v_["nr"] in wahl: continue
            qs.add(quelle_von(v_["nr"])); wahl.append(v_["nr"]); n_ += 1
            if n_ >= a.bilder_auto: break
    zeich = seg
    if not seg and E_["info"].get("stufe1_beste_verfeinert"):            # nichts angenommen: beste (verworfene) Bruecke magenta zeigen
        zeich = [dict(stufe=0, a=E_["info"]["stufe1_beste_verfeinert"]["a"], b=E_["info"]["stufe1_beste_verfeinert"]["b"])]
    for nr in wahl:
        c = next((c for c in kams if nr in c["nr"]), None)
        if c is None:
            kp = sorted(glob.glob(os.path.join(od, "messprotokoll", f"K-*{nr}*.json")))
            if not kp: print(f"Bild {nr}: keine Kamera", flush=True); continue
            k = json.load(open(kp[0]))["kamera"]; import pfade
            fp = (glob.glob(os.path.join(root, obj["fotos_dir"], os.path.basename(kp[0])[2:-5] + "*")) or pfade.foto_aus_k(k) or [None])[0]
            c = dict(nr=os.path.basename(kp[0])[2:-5], k=k, foto=fp)
        if not c.get("foto"): continue
        for tag, m_ in (("ohne", mesh), ("mit", neu)) if tm is not None else (("ohne", mesh),):
            p = ueberlagerung(c["k"], c["foto"], m_, kasten, zeich, os.path.join(a.aus, f"kanten_{c['nr'][:40]}_{tag}.jpg"),
                              titel=f"{c['nr'][:30]} rot=Modell {tag} Verbindung, gruen=Bruecke gelb=Stufe2 magenta=verworfen")
            print(f"Bild {c['nr']} {tag}: {p}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
