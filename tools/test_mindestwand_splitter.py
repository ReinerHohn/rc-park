"""Test (01.12.2026, Befund KET49): mindestwand darf keine Null-Volumen-Splitter erzeugen (Klasse, nicht Einzelfall).
Anlass: Generator schwabentor-1122 (Kurzkette 1201p, Hauptstand): mindestwand machte aus 483k Dr. / 19 Teilen 1,46 Mio. Dr. / 11 995 Teile
(Splitter Median 0,013 mm dick) -> 19 203 bzw. 52 336 Kneifkanten -> KNEIFKANTEN-FLUT (KET48), voller Bau unmoeglich.
Ursache-KLASSE (gemessen an synthetischen Koerpern, siehe Bericht KET49):
  (a) RISSE: das Fuellvolumen model + Hohlraum vereinigt zwei Koerper mit gemeinsamer, aber UNTERSCHIEDLICH triangulierter schraeger Grenzflaeche
      (Fensterschnitte teilen sie im Modell, im Hohlraum nicht) -> Null-Volumen-Spalten im Inneren; die Erosion (15 verschobene Kopien) vervielfacht
      jeden Spalt zu Blechen, die die echten Bandteile verbinden (alle Bandteile 2V/A < 0,05 mm);
  (b) NICHT-MONOTONE EROSION: hohlraum() erodiert durch Schnitt verschobener Kopien; an konkaven Kanten ist Erosion(e) bei e < d NICHT in Erosion(d)
      enthalten -> entlang jeder konkaven Kante ein Splitter der Dicke ~|d - e| (hier 0,03 mm), so lang wie die Kante.
Geprueft (Gebaeude gedreht 17 Grad + Zylinder + Helm + 6 Fenster + Rille/Mulde NACH aushoehlen, wie Fugen/Relief):
  1. kein Teil des Ergebnisses duenner als SPLITTER_DICKE_ANTEIL * MINMM (heute ~100 Splitter)
  2. Teilezahl unveraendert (heute +100), Kneifkanten <= 50 (heute ~400), Dreiecke < 3x Eingang (heute 6x)
  3. Gestalt: echtes Band (Rille/Mulde/Fensterkragen) bleibt - Volumen gleich dem Band aus dem rissfreien Referenzfuellkoerper (+-5 %)
  4. Gegenprobe achsparallel (keine Risse, keine Splitter): Bandvolumen wie bisher (+-1 %)
  5. Gegenprobe ohne Hohlraum: Modell unveraendert, info None; info nennt verworfene Splitter (sichtbarer Zaehler)
  6. Mehrere Wandstaerken (WAND_MM 1,2 / 1,5 / 2,0) und Drehungen (17 / 33 Grad): je 1. + 2. gruen (Generalisierung)."""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
from manifold3d import Manifold as M
import bauteile as BT

FEHLER = []
def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text, flush=True)
    if not ok: FEHLER.append(text)

K_ = 1000.0 / 87.0; MM = 0.8

def kneif(m):
    me = m.to_mesh(); V = np.array(me.vert_properties)[:, :3].astype(np.float64); F = np.asarray(me.tri_verts)
    vq, inv = BT.unique_zeilen(np.round(V, 3), inverse=True, stellen=3); F = inv[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    e = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); _u, cnt = BT.unique_zeilen(e, counts=True); return int((cnt > 2).sum())

def stl_teile(m):
    """Wie es gedruckt wird: STL ueber stl_schreiben (mindestwand + kneifkanten_schliessen + Kruemel) schreiben, einlesen, Teile ueber Kanten mit genau 2 Flaechen.
    -> (2V/A je Teil, Kneifkanten im STL)."""
    import tempfile
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    with tempfile.TemporaryDirectory() as td:
        p_ = os.path.join(td, "t.stl"); BT.stl_schreiben(m, p_)
        r = np.fromfile(p_, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), offset=84)
    P = r["v"].reshape(-1, 3).astype(np.float64); vq, inv = np.unique(P, axis=0, return_inverse=True); F = inv.reshape(-1, 3); V = vq
    e_ = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); fi_ = np.tile(np.arange(len(F)), 3); o_ = np.lexsort((e_[:, 1], e_[:, 0])); e_, fi_ = e_[o_], fi_[o_]
    st_ = np.r_[0, np.flatnonzero((e_[1:] != e_[:-1]).any(1)) + 1]; ln_ = np.diff(np.r_[st_, len(e_)]); g_ = st_[ln_ == 2]
    nk, tl = connected_components(coo_matrix((np.ones(len(g_)), (fi_[g_], fi_[g_ + 1])), shape=(len(F), len(F))), directed=False)
    a_, b_, c_ = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    v = np.abs(np.bincount(tl, np.einsum("ij,ij->i", a_, np.cross(b_, c_)) / 6.0, minlength=nk)); a = np.bincount(tl, 0.5 * np.linalg.norm(np.cross(b_ - a_, c_ - a_), axis=1), minlength=nk)
    return 2 * v / np.maximum(a, 1e-12), int((ln_ > 2).sum())

def bau(rot, wand_mm=1.2, spaet=True):
    d = wand_mm / K_
    K = M.cube((6.0, 5.0, 12.0)) + M.cylinder(14.0, 1.2, 1.2, 48).translate((7.0, 2.0, 0)) + M.cylinder(4.0, 3.5, 0.2, 7).translate((3.0, 2.5, 12.0))
    K = K.rotate((0, 0, rot))
    fen = [M.cube((0.6, 2.0, 1.0)).translate((1 + 0.8 * i, -0.5, 3 + (i % 2))).rotate((0, 0, rot)) for i in range(6)]
    BT.DURCH.clear(); model, _n, _v = BT.aushoehlen(K, d=d, schnitte=fen)
    spaete = []
    if spaet:                                                            # nach aushoehlen: Rille 0,6 mm + Mulde 1 mm tief (Fugen/Relief) -> Schale unter MINMM
        spaete = [M.cube((10, 0.6 / K_, 0.03)).translate((-2, -0.3 / K_, 6.0)).rotate((0, 0, rot)),
                  M.cube((1.0, 1.0 / K_, 1.0)).translate((2.0, -0.5 / K_, 8.0)).rotate((0, 0, rot))]
        for s in spaete: model = model - s
    return K, model, spaete

def referenzband(K, spaete, e):
    """Band aus einem RISSFREIEN Fuellkoerper (Koerper ohne Fensterteile ausserhalb des Hohlraums, minus spaete Schnitte) - nur zum Vergleich der Gestalt."""
    k3 = (K_, K_, K_); R = BT.HOHL["raum"].scale(k3); W = BT.HOHL["schnitte"].scale(k3)
    S = K.scale(k3) - (W - R)
    for s in spaete: S = S - s.scale(k3)
    b = BT._schalenband(S, R, e) - W
    tl = [t for t in b.decompose() if 2 * abs(t.volume()) / max(t.surface_area(), 1e-12) >= BT.SPLITTER_DICKE_ANTEIL * MM] if hasattr(BT, "SPLITTER_DICKE_ANTEIL") else []
    return sum(t.volume() for t in tl)

def lauf(rot, wand_mm=1.2, spaet=True):
    os.environ["WAND_MM"] = str(wand_mm)
    K, model, spaete = bau(rot, wand_mm, spaet)
    m = model.scale((K_, K_, K_)); m2, info = BT.mindestwand(m, k=K_, min_mm=MM)
    th, kn = stl_teile(m); n0 = len([t for t in m.decompose() if 2 * abs(t.volume()) >= tau * t.surface_area()])
    return K, spaete, m, m2, info, th, n0, kn

tau = getattr(BT, "SPLITTER_DICKE_ANTEIL", 0.1) * MM
# 1.-3. gedrehtes Gebaeude, Wand 1,2 mm (wie Generator: WAND_MM 1,2 = 1,5 * MINMM -> e knapp unter d)
K, spaete, m, m2, info, th, n0, kn_stl = lauf(17.0)
pruef((th < tau).sum() == 0, "1. keine Splitter duenner %.2f mm im STL (%d gefunden, info %s)" % (tau, (th < tau).sum(), info))
pruef(len(th) == n0, "2a. Teilezahl im STL unveraendert (%d -> %d)" % (n0, len(th)))
kn = kneif(m2); pruef(kn <= 50 and kn_stl == 0, "2b. Kneifkanten nach mindestwand <= 50 (%d), im STL 0 (%d)" % (kn, kn_stl))
pruef(m2.num_tri() < 3 * m.num_tri(), "2c. Dreiecke < 3x Eingang (%d -> %d)" % (m.num_tri(), m2.num_tri()))
e = 1.5 * MM; dk = 1.2
if abs(e - dk) < 0.03: e = dk - 0.03
vref = referenzband(K, spaete, e); vb = (info or {}).get("band_mm3", 0.0)
pruef(vref > 1.0 and abs(vb - vref) <= 0.05 * vref, "3. echtes Band bleibt: %.2f mm3 (Referenz rissfrei %.2f mm3)" % (vb, vref))
weg = (m - m2).volume(); dazu = m2.volume() - m.volume()
pruef(weg < 0.01 and abs(dazu - vb) <= 0.05 * max(vb, 1e-9), "3b. Aussenseite unveraendert: vom Modell entfernt %.4f mm3 (< 0,01), zugefuegt %.2f mm3 = Band %.2f mm3" % (weg, dazu, vb))
pruef(bool(info) and "splitter_verworfen" in info, "5b. info nennt verworfene Splitter (%s)" % info)
# 4. Gegenprobe achsparallel: Band wie bisher (alte Rechnung ohne Rissschutz/Filter = Referenz)
K0, sp0, m0, m02, info0, th0, n00, _kn0 = lauf(0.0)
vref0 = referenzband(K0, sp0, e)
zu0 = info0.get("kneif_zuschlag_mm3", 0.0)   # Kloetze an Kneifkanten im Band (KET49 d) fuellen nur Hohlraum innen
pruef((th0 < tau).sum() == 0 and abs(info0["band_mm3"] - zu0 - vref0) <= 0.01 * vref0 and zu0 <= 0.05 * vref0,
      "4. achsparallel: keine Splitter, Band %.2f mm3 - Kneif-Kloetze %.2f mm3 = Referenz %.2f mm3 (+-1 %%, Kloetze <= 5 %%)" % (info0["band_mm3"], zu0, vref0))
# 4b. Netz-Filter (numpy) == Filter ueber decompose() (gleiche Teile, gleiches Volumen, kein Rueckfall)
k3 = (K_, K_, K_); _K, _m, _s = bau(17.0); Rr = BT.HOHL["raum"].scale(k3)
bb = BT._schalenband(_m.scale(k3) + BT._raum_ueberlappend(Rr, BT.RISS_UEBERLAPP_ANTEIL * MM), Rr, 1.17) - BT.HOHL["schnitte"].scale(k3)
bf, inf_ = BT._band_splitter_verwerfen(bb, tau)
dk_ = [t for t in bb.decompose() if 2 * abs(t.volume()) >= tau * t.surface_area()]
pruef(inf_["band_teile"] == len(dk_) and abs(bf.volume() - sum(t.volume() for t in dk_)) < 1e-6 * max(bf.volume(), 1) and "nicht_gefiltert" not in inf_,
      "4b. Netz-Filter = decompose-Filter: %d/%d Teile, %.4f/%.4f mm3, %s" % (inf_["band_teile"], len(dk_), bf.volume(), sum(t.volume() for t in dk_), inf_))
# 5. ohne Hohlraum: unveraendert
BT.HOHL.clear(); w = M.cube((10.0, 10.0, 10.0)); w2, i2 = BT.mindestwand(w, k=K_, min_mm=MM)
pruef(i2 is None and w2.volume() == w.volume(), "5. ohne Hohlraum: Modell unveraendert, info None")
# 6. Generalisierung: andere Drehung / Wandstaerken
for rot, wmm in ((33.0, 1.2), (17.0, 1.5), (33.0, 2.0)):
    _K, _s, mm_, mm2, inf, thx, nx, knx = lauf(rot, wmm)
    pruef((thx < tau).sum() == 0 and len(thx) == nx and kneif(mm2) <= 50 and knx == 0, "6. Drehung %g, Wand %.1f mm: Splitter im STL %d, Teile %d -> %d, Kneifkanten %d (STL %d), Band %s mm3"
          % (rot, wmm, (thx < tau).sum(), nx, len(thx), kneif(mm2), knx, (inf or {}).get("band_mm3")))
# 7. lose Bandteile (ohne Modellkontakt) werden erkannt, am Modell haengende nicht (Gegenprobe)
_K, _mo, _s = bau(17.0); mo = _mo.scale((K_, K_, K_)); c0 = np.asarray(BT.HOHL["raum"].scale((K_, K_, K_)).bounding_box())
mitte = (c0[:3] + c0[3:]) / 2; los_ = M.cube((2.0, 2.0, 2.0)).translate(tuple(mitte))
an_ = M.cube((2.0, 2.0, 2.0)).translate(tuple(np.asarray(mo.to_mesh().vert_properties)[0, :3] - 1.0))     # um eine Modellecke = ueberlappt das Modell
kae = BT._lose_teile_kaesten(mo + los_ + an_, mo)
pruef(len(kae) == 1 and np.allclose(kae[0][0], np.asarray(los_.bounding_box())[:3]), "7. loses Teil erkannt (%d Kaesten), anhaengendes nicht: %s" % (len(kae), [(np.round(a, 2).tolist(), np.round(b, 2).tolist()) for a, b in kae]))
os.environ.pop("WAND_MM", None)
print("ERGEBNIS:", "ALLES GRUEN" if not FEHLER else "%d ROT" % len(FEHLER))
sys.exit(1 if FEHLER else 0)
