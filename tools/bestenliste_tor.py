#!/usr/bin/env python3
"""bestenliste_tor.py - BESTENLISTEN-TOR: jeder Lauf (voll UND Kurzkette) gegen den BESTEN bekannten Stand je Region, nicht nur gegen den Vorlauf
(07.12.2026, Befunde TOR125/TOR126, Coordinator: "Ein Rueckschritt gegen den BESTEN frueheren Stand bleibt in keinem Test rot").
Verwandt/Vorlaeufer: tools/aenderung_foto_tor.py (gepaarter Vergleich ZWEIER STLs mit dem Finder-Lineal - hier wiederverwendet: umgebung,
_finder_masken, masken_vergleich, regionen, bild; nichts dupliziert), tools/abweichungsfinder.py (Lineal), tools/bestand_tor.py (Zonen-F1 gegen
einen Bestand vom 25.11., nur 15 Zonen), tools/kurzkette.py (neue_rueckschritte: 'geerbt' = im eingefrorenen Stand schon rot -> nicht rot).

WARUM (gemessen 07.12., Klasse "Rueckschritt gegen den besten Stand bleibt still"):
  (1) Kurzkette und Bestand-Tor vergleichen gegen den VORLAUF bzw. eingefrorenen Stand; was dort schon schlecht ist, heisst 'geerbt' und ist nicht rot
      (tools/kurzkette.py neue_rueckschritte). Kurzkette kurz_20261207_162909 lief auf stand_20261207_103053 = main1207c, das Vordach-Ende (r04) und
      den Phantom-Balken (r06) schon hatte -> kurz1207e erbte beides still.
  (2) Bestand-Tor misst 15 Zonen mit F1 gegen den Bestand vom 25.11. (bestand.json) - Vordach rechts/Galerie-Umgebung liegen in keiner Zone.
  (3) aenderung_foto_tor (fand r04/r06) lief nur im vollen Lauf, nur gegen den neuesten Stand (= Vorlauf), nur als HINWEIS, in keiner Kurzkette, und
      seine Regionen wurden nie Befund/Merge-Sperre.
LOESUNG: Referenzen = BESTENLISTE (modelle/<obj>/bestand/bestenliste.json: frueher abgenommene STLs, je Referenz 'ausgenommen' = Kaesten, in
  denen ein spaeterer Stand mit Beleg als gleich gut/besser entschieden wurde -> Bestenliste JE REGION) + optional der Vorlauf. Das neue STL wird je
  Kamera EINMAL mit dem Finder-Lineal gemessen; die Masken jeder Referenz kommen aus einem Zwischenspeicher (je STL-sha + Lineal-Code), so kostet
  eine weitere Referenz fast nichts. Je Referenz Abstimmung wie aenderung_foto_tor (oertlich verrechnet, >= MIN_FOTOS, Zweidrittelmehrheit).
  SCHLECHTER gegen IRGENDEINE Referenz (ausserhalb ihrer ausgenommen-Kaesten) und Laenge >= MELDE_M = ROT-Eintrag mit Kennung
  'bestenliste@x..y..z..' (Modellrahmen m). Gedeckt nur durch einen Befund (tools/befunde_status.json) mit Kennung 'bestenliste@...' in der
  Region (Kasten + BUENDEL_M), der laut befund_status.deckt_merge gilt (geduldet mit Nutzerzitat oder in_arbeit in der Frist).
  Gestalt kommt nie aus diesem Tor (es urteilt nur ueber Aenderungen gegen Fotos; GESTALT NUR AUS FOTOKANTEN).
Aufruf:
  tools/py seg tools/bestenliste_tor.py pruefen modelle/<obj>/objekt.json --neu X.stl --aus DIR [--vorlauf V.stl] [--audit modelle/<obj>/audit] [--kameras 0] [--faeden N]
    (08.12.2026: Cache-Schluessel nach INHALT, nicht Pfad der Repo-Kopie; fehlende Masken in Faeden, Standard freie Kerne <= 6. Messung
     Doku/projekt/betrieb/laufzeit-gpu.md: 553 -> 110 s je Kurzkette, Ausgabe identisch.)
  python3 -I tools/bestenliste_tor.py liste <obj>
  python3 -I tools/bestenliste_tor.py aufnehmen <obj> NAME X.stl --grund "<Beleg: Lauf, Bild neben Bestand>" [--finder <lauf>/finder/liste/abweichungen.json]
    (09.12.2026 S2: schreibt dazu modelle/<obj>/bestand/finder_bezug.json aus der Finder-Liste desselben STL - Bezug der Kurzketten-Restkarte; sonst laute Zeile)
  python3 -I tools/bestenliste_tor.py ausnehmen <obj> NAME --kasten x0,y0,z0,x1,y1,z1 --grund "<Beleg>" [--befund TOR..]
rc pruefen: 0 = kein ungedeckter Rueckschritt, 5 = ROT (Zeilen 'BESTENLISTE RUECKSCHRITT ...'), 2 = kein Urteil (keine Referenz/Kameras/STL).
Ausgabe: DIR/bestenliste_tor.json (+ Kopie <audit>/bestenliste_tor.json, Feld 'rot' fuer rot_inventar/merge_sperre), DIR/bilder/bNN.jpg (FOTO|REF|NEU).
Test: tools/test_bestenliste_tor.py."""
import os, sys, json, time, shutil, hashlib, argparse
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

CACHE = os.environ.get("RCPARK_BESTENLISTE_CACHE", "/media/oem/rcdaten/rc-park_bestenliste_cache")
ABLAGE = os.environ.get("RCPARK_BESTENLISTE_ABLAGE", "/media/oem/rcdaten/rc-park_bestand")
MELDE_M = 10.0      # B gemessen 07.12. (Beweislauf 1206d->1207c/kurz1207e, Bilder je Region): Regionen mit Netto-Kantenlaenge < 10 m ueber alle Fotos waren
                    #   Vernetzungs-/Detailrauschen (1-5 Voxel, 3-8 Fotos), die Nutzerfunde r04 (133 m) und r06 (110 m) liegen weit darueber. Herleitung im Bericht.
LINEAL = ("abweichungsfinder.py", "fotokanten_tor.py", "aenderung_foto_tor.py", "wolke_verdeckung.py")   # Code, der die Masken bestimmt -> Cache-Schluessel


def _AT():
    import aenderung_foto_tor as AT
    return AT


def _sha_datei(p, n=16):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()[:n]


def lineal_sha():
    h = hashlib.sha256()
    for n in LINEAL:
        p = os.path.join(HIER, n)
        if os.path.exists(p): h.update(open(p, "rb").read())
    return h.hexdigest()[:10]


def messgeraet_kennung(U, neu=None):
    """10.12.2026 S01 MESSGERAET-KENNUNG (Klasse messgeraet_wechsel, MM70/MM74): kurz_20261210_153506 -> 200352, STL bitgleich, Kamera-Pool 452 -> 952
    (M1c/M1d kamera_kanten_guete: 500 Kameras per Kantenbeleg zugelassen), Kamerasatz 161 -> 231, Regionssumme 688 -> 1689 m; kette_urteil meldete 6 Regionen
    'neu schlechter'. Die Datei trug nur die Kamerazahl. Jetzt alles, was das Lineal ausmacht und NICHT vom gemessenen STL abhaengt (Lineal-Code, Pool-Groesse,
    Zahl Kantenbeleg-Kameras), plus der Kamerasatz selbst (haengt ueber die Sichtwahl leicht vom STL ab) und das STL. Vergleich: kette_urteil.messgeraet_paar."""
    nrs = sorted(str(c.get("nr") if c.get("nr") is not None else c.get("foto")) for c in U.get("kams") or [])
    return dict(lineal=lineal_sha(), pool_n=int(U.get("n_alle") or 0), kanten_beleg=sum(1 for c in U.get("kams") or [] if c.get("beleg") == "kanten"),
                n_kameras=len(nrs), kamerasatz_sha=hashlib.sha256("\n".join(nrs).encode()).hexdigest()[:16], kamerasatz=nrs,
                neu_sha=_sha_datei(neu) if neu and os.path.isfile(neu) else None)


def liste_pfad(obj_name, root=None):
    return os.path.join(root or os.path.dirname(HIER), "modelle", obj_name, "bestand", "bestenliste.json")


def liste_laden(pfad):
    if not os.path.exists(pfad): return dict(referenzen=[])
    return json.load(open(pfad))


# ---------------------------------------------------------------- Zwischenspeicher der Finder-Masken je (STL, Lineal, Kamera)
# 08.12.2026 LAUFZEIT (Kurzkette kurz_20261208_105634: 465 s, Cache-Treffer Referenzen 0/284 in der Messung): der Schluessel enthielt PFADE (Foto,
# seg_dir, Wolke, Himmel-Ordner), und jede Kurzkette arbeitet in einer eigenen Repo-Kopie (kurz_<zeit>/repo/...) -> jede Kette ein neuer Cache-Ordner,
# main1206d und Vorlauf wurden in JEDER Kette neu gerendert (38 Ordner, 617 MB, je 3 pro Lauf). Jetzt INHALT statt Pfad: Foto = Name + Groesse,
# Himmel/Segmentierung je Kamera = sha der Datei, die foto_messen liest, Wolke = echter Pfad + Groesse + mtime. RCPARK_BESTENLISTE_PFADSCHLUESSEL=1 = alter Schluessel.
PFADSCHLUESSEL = os.environ.get("RCPARK_BESTENLISTE_PFADSCHLUESSEL", "0") == "1"


def _datei_abdruck(p, inhalt=True):
    """Fingerabdruck einer Eingabedatei unabhaengig vom Ort: sha des Inhalts (kleine Masken) bzw. Name + Groesse (+ mtime) (Foto/Wolke); None = fehlt."""
    if not p or not os.path.exists(p): return None
    if inhalt: return _sha_datei(p, 16)
    st = os.stat(p); return [os.path.basename(p), st.st_size]


def _kam_eingaben(cam, U):
    """Was foto_messen je Kamera AUSSER Modell und Kamera liest: Foto, Himmel (erste umriss_<nr>.png in hdirs bzw. <nr>.kein im letzten), Segmentierung."""
    nr = cam["nr"]; hd = list(U.get("hdirs") or []); him = None
    for d in hd:
        p = os.path.join(d, f"umriss_{nr}.png")
        if os.path.exists(p): him = ["png", _datei_abdruck(p)]; break
    if him is None and hd: him = ["kein", os.path.exists(os.path.join(hd[-1], f"{nr}.kein"))]
    sd = U.get("seg_dir"); seg = _datei_abdruck(os.path.join(sd, nr + ".png")) if sd else None
    return [_datei_abdruck(cam.get("foto"), inhalt=False), him, seg]


def _kam_schluessel(cam, rv, U=None):
    k = cam["k"]; R = np.round(np.asarray(cam.get("R") if cam.get("R") is not None else k.get("R", []), float), 9).tolist()
    if PFADSCHLUESSEL or U is None: ein = cam.get("foto")
    else: ein = _kam_eingaben(cam, U)
    s = json.dumps([cam["nr"], ein, R, k.get("t"), k.get("f_px"), k.get("cx"), k.get("cy"), k.get("k1"), k.get("bild"), list(map(float, rv))],
                   sort_keys=True, default=str)
    return hashlib.sha256(s.encode()).hexdigest()[:20]


def _umgebung_schluessel(U):
    """Teil des Ordnernamens: alles, was fuer ALLE Kameras gleich gilt (Segmentierung an/aus + Klassennamen, Fremdverdecker-Wolke)."""
    if PFADSCHLUESSEL: return hashlib.sha256(json.dumps([U.get("seg_dir"), U.get("wolke"), str(U.get("hdirs"))], default=str).encode()).hexdigest()[:8]
    w = U.get("wolke"); wa = None
    if w and os.path.exists(w): st = os.stat(os.path.realpath(w)); wa = [os.path.realpath(w), st.st_size, int(st.st_mtime)]
    return "i" + hashlib.sha256(json.dumps([bool(U.get("seg_dir")), sorted((U.get("segnamen") or {}).items()), wa], default=str).encode()).hexdigest()[:8]


# 17.12.2026 RENDER-SCHLUESSEL (Plan B4, kurz_20261217_102929: bestenliste_pruefung 659 s, Masken rechnen 271 s fuer 295 + 237 Renders, Cache-Ordner
# je STL-sha -> eine Aenderung IRGENDWO rendert JEDE Kamera neu). foto_messen liest das Modell NUR ueber rendern() (Treffer, Tiefe, Normale, Kosinus;
# R/t/C aus der Kamera). Schluessel je Kamera = sha dieser Felder + Kamera-Schluessel + Lineal; foto_messen bekommt GENAU diesen Render als Vorgabe
# (je Faden, _RENDER_VORGABE) -> Ergebnis per Konstruktion gleich. Eintrag nur, wenn die Vorgabe verbraucht wurde. Index: <cache>/<obj>/render_<lineal>_<breite>_<umg>/.
# Test tools/test_bestenliste_render_schluessel.py; Schalter RCPARK_BESTENLISTE_RENDER (1 = an).
RENDER_AN = os.environ.get("RCPARK_BESTENLISTE_RENDER", "0") == "1"
import threading as _threading
_RENDER_VORGABE = _threading.local()
_RENDERN_ORIG = [None]


def _rendern_mit_vorgabe(cam, ray, mesh, P0):
    v = getattr(_RENDER_VORGABE, "v", None)
    if v is not None and v[0] == (id(cam), id(ray), P0["W"], P0["H"], float(P0["f"]), float(P0["cx"]), float(P0["cy"])):
        _RENDER_VORGABE.v = None; return v[1]
    return _RENDERN_ORIG[0](cam, ray, mesh, P0)


def _vorgabe_einbauen(AF):
    if _RENDERN_ORIG[0] is None: _RENDERN_ORIG[0] = AF.rendern; AF.rendern = _rendern_mit_vorgabe


def render_hash(r):
    h = hashlib.sha1()
    for x in r[:4]:
        a = np.ascontiguousarray(np.asarray(x)); h.update(f"{a.dtype}{a.shape}".encode()); h.update(a.tobytes())
    return h.hexdigest()[:24]


def masken_packen(m):
    """Finder-Masken -> kompakt (Tiefe float16, Masken bitgepackt). Auch das NEUE Modell geht durch diese Rundung, damit Null = 0 bleibt."""
    H, W = m["dep"].shape
    kp = [np.nan if m.get(k) is None else float(m[k]) for k in ("kam_px", "kam_px_eigen")]   # S2: Lineal (benutztes / eigenes Kamerarauschen) mitspeichern
    return dict(dep=np.where(m["hit"], m["dep"], np.nan).astype(np.float16), bad=np.packbits(m["bad"]), me=np.packbits(m["me"]),
                R=np.asarray(m["R"], float), t=np.asarray(m["t"], float), P0=np.array([m["P0"][k] for k in ("W", "H", "f", "cx", "cy")], float),
                kam=np.array(kp, float))


def masken_entpacken(z):
    W, H, f, cx, cy = [float(x) for x in z["P0"]]; W, H = int(W), int(H)
    dep = z["dep"].astype(np.float32); hit = np.isfinite(dep)
    m = dict(hit=hit, dep=dep, bad=np.unpackbits(z["bad"])[:H * W].reshape(H, W).astype(bool), me=np.unpackbits(z["me"])[:H * W].reshape(H, W).astype(bool),
             R=np.asarray(z["R"]), t=np.asarray(z["t"]), P0=dict(W=W, H=H, f=f, cx=cx, cy=cy))
    if "kam" in z:
        k = [None if not np.isfinite(x) else float(x) for x in np.asarray(z["kam"], float)]; m["kam_px"], m["kam_px_eigen"] = k[0], k[1]
    return m


def _kam_kennung(kam):
    """Teil des Cache-Dateinamens je Lineal (S2): eigenes Kamerarauschen = '' (wie bisher), fest None = '_kN', fest x = '_k<x>'."""
    if isinstance(kam, str) and kam == _AT().AF.KAM_EIGEN: return ""
    return "_kN" if kam is None else f"_k{float(kam):.4f}"


class Masken:
    """Finder-Masken eines STL je Kamera, mit Zwischenspeicher. mesh wird erst geladen, wenn eine Kamera fehlt (Referenz meist voll im Cache).
    Je Kamera und LINEAL (S2): Referenzen mit eigenem Kamerarauschen (EIGEN), das neue Modell mit dem kam_px der jeweiligen Referenz."""
    EIGEN = object()
    def __init__(self, stl, obj, U, breite, cache=CACHE, objname="obj"):
        self.stl, self.obj, self.U, self.breite = stl, obj, U, breite
        zus = _umgebung_schluessel(U)
        self.dir = os.path.join(cache, objname, f"{_sha_datei(stl)}_{lineal_sha()}_{breite}_{zus}") if cache else None
        self.rdir = os.path.join(cache, objname, f"render_{lineal_sha()}_{breite}_{zus}") if cache else None   # 17.12. Render-Index (B4)
        self.ray = None; self.treffer = self.neu = self.render_treffer = 0; self.mem = {}
        import threading; self._lock = threading.Lock()

    def _mesh(self):
        with self._lock:                                                                    # Faeden: Netz/Embree-Szene nur einmal bauen
            if self.ray is None:
                from trimesh.ray.ray_pyembree import RayMeshIntersector
                m, _ = _AT().mesh_laden(self.stl, self.obj); m.apply_translation(self.U["rv"]); self.ray = (RayMeshIntersector(m), m)
        return self.ray

    def _pfad(self, cam, kam):
        return os.path.join(self.dir, _kam_schluessel(cam, self.U["rv"], self.U) + _kam_kennung(kam) + ".npz") if self.dir else None

    def _laden(self, p):
        """-> ('ok', gepackt) / ('grund', Text) / None (fehlt oder kaputt)."""
        if not p or not os.path.exists(p): return None
        try:
            z = np.load(p, allow_pickle=False)
            if "grund" in z.files: return ("grund", str(z["grund"]))
            if "kam" not in z.files: return None                                            # S2: Eintrag ohne Lineal (vor 10.12.) -> neu rechnen
            return ("ok", {k: z[k] for k in z.files})
        except Exception: return None                                                       # kaputte Datei -> neu rechnen

    def vorhanden(self, cam, kam=EIGEN):
        kam = self._eigen(kam); p = self._pfad(cam, kam)
        return (cam["nr"], _kam_kennung(kam)) in self.mem or bool(p and os.path.exists(p))  # kaputte Datei: holen() rechnet seriell nach

    @staticmethod
    def _eigen(kam):
        return _AT().AF.KAM_EIGEN if kam is Masken.EIGEN else kam

    def rechnen(self, cam, kam=EIGEN):
        """Finder-Masken rendern + in den Cache schreiben; Ergebnis gepackt im Speicher (Lauf ohne Cache rechnet nicht doppelt). Fadensicher.
        kam = Masken.EIGEN (Standard: eigenes Kamerarauschen) oder das Lineal der Referenz (float/None, S2 gepaart)."""
        kam = self._eigen(kam); p = self._pfad(cam, kam); ray, mesh = self._mesh(); U = self.U; AT = _AT(); rp = None
        if RENDER_AN and self.rdir:                                                         # 17.12. B4: gleicher Render -> Masken eines frueheren STL
            im, P0 = AT.AF.foto_arbeit(cam, self.breite)
            if im is not None:
                _vorgabe_einbauen(AT.AF); rr = _RENDERN_ORIG[0](cam, ray, mesh, P0)
                rp = os.path.join(self.rdir, f"{_kam_schluessel(cam, U['rv'], U)}_{render_hash(rr)}{_kam_kennung(kam)}.npz")
                e = self._laden(rp)
                if e is not None:
                    if p: os.makedirs(self.dir, exist_ok=True); self._verknuepfen(rp, p)
                    with self._lock: self.mem[(cam["nr"], _kam_kennung(kam))] = e; self.render_treffer += 1
                    return e
                _RENDER_VORGABE.v = ((id(cam), id(ray), P0["W"], P0["H"], float(P0["f"]), float(P0["cx"]), float(P0["cy"])), rr)
        try: m, g = AT._finder_masken(cam, ray, mesh, U["hdirs"], U["seg_dir"], U["segnamen"], self.breite, kam_px_fest=kam)
        finally:
            verbraucht = rp is not None and getattr(_RENDER_VORGABE, "v", None) is None; _RENDER_VORGABE.v = None
        e = ("grund", str(g)) if m is None else ("ok", masken_packen(m))
        if p:
            os.makedirs(self.dir, exist_ok=True); tmp = p + f".{os.getpid()}.tmp.npz"
            if m is None: np.savez(tmp, grund=np.array(str(g)))
            else: np.savez_compressed(tmp, **e[1])
            os.replace(tmp, p)
            if verbraucht: os.makedirs(self.rdir, exist_ok=True); self._verknuepfen(p, rp)   # nur belegte Eintraege (foto_messen las genau diesen Render)
        with self._lock: self.mem[(cam["nr"], _kam_kennung(kam))] = e; self.neu += 1
        return e

    @staticmethod
    def _verknuepfen(q, z):
        """Harter Link (kein Platz), sonst Kopie; atomar ueber eine Temp-Datei."""
        tmp = z + f".{os.getpid()}.{_threading.get_ident()}.tmp"
        try: os.link(q, tmp)
        except OSError: shutil.copyfile(q, tmp)
        os.replace(tmp, z)

    def holen(self, cam, kam=EIGEN):
        """-> (masken dict, None) oder (None, Grund)."""
        kam = self._eigen(kam); key = (cam["nr"], _kam_kennung(kam)); e = self.mem.get(key)
        if e is None:
            e = self._laden(self._pfad(cam, kam))
            if e is not None: self.treffer += 1; self.mem[key] = e                           # je Block einmal laden (pruefen leert mem nach dem Block)
        if e is None: e = self.rechnen(cam, kam)
        if e[0] == "grund": return None, e[1]
        return masken_entpacken(e[1]), None


# 17.12.2026 P-N (kurz_20261217_004231, bestenliste@x-7.9y15.2z31.5 Sued-Uhr 'gewachsen x1.57' 249 -> 392 m, Bild Bezug/Neu fast gleich, Finder-Flecken
# an der Uhr unveraendert): dieses Tor lud elemente.json 'zeitveraenderlich.teile' NIE (AF.ZEITV setzt nur das Finder-Hauptprogramm) -> Zeiger, deren
# Stellung aus EINEM Foto stammt, zaehlten in jedem Foto anderer Uhrzeit als Form; jede Zeigeraenderung wuerfelte schlechter/besser. Jetzt wie der
# Finder: Modellpixel <= r + TOL_M von einer Kapsel (je Zeigerebene eigene Kapsel, Tiefe zaehlt) zaehlen weder alt noch neu - NACH dem Cache
# (Masken bleiben unveraendert, Cache-Schluessel gleich), Kapseln = Vereinigung aus elemente.json neben JEDEM verglichenen STL (gepaart).
# RCPARK_BESTENLISTE_ZEITV=0 = alter Weg (gepaarte Messung). Test tools/test_bestenliste_zeitv.py.
ZEITV_AN = os.environ.get("RCPARK_BESTENLISTE_ZEITV", "1") != "0"


def zeitv_fuer_stls(stls, obj_name):
    """Zeitkapseln (AF.zeitv_laden, Modellrahmen) aus <repo>/modelle/<obj>/elemente.json neben jedem STL (<repo>/modelle/stl/X.stl). -> (Liste, info).
    STL ohne elemente.json (Bestenliste-Ablage) -> laute Zeile, zaehlt nicht."""
    AF = _AT().AF; K = []; quellen = []
    for s in stls:
        if not s: continue
        eo = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(s))), obj_name)
        if not os.path.isfile(os.path.join(eo, "elemente.json")):
            print(f"  zeitveraenderlich: {s} ohne elemente.json daneben - keine Kapseln aus diesem Stand", flush=True); continue
        k_ = AF.zeitv_laden(eo, np.zeros(3)); K += k_; quellen.append(dict(stl=s, kapseln=len(k_)))
    return K, dict(kapseln=len(K), elemente=sorted({k["element"] for k in K}), quellen=quellen)


def zeitv_ausschluss(m, kaps, rv):
    """Pixel einer Finder-Maske, deren Modellpunkt <= r + TOL_M von einer Kapsel liegt (wie AF.zeitv_maske, 5x5 geweitet wie im Finder)."""
    import cv2
    AF = _AT().AF; hit = m["hit"]; ex = np.zeros(hit.shape, bool)
    if not kaps or not hit.any(): return ex
    P0 = m["P0"]; f = float(P0["f"]); ys, xs = np.nonzero(hit); z = np.asarray(m["dep"], np.float64)[ys, xs]
    Xc = np.stack([(xs + 0.5 - P0["cx"]) / f * z, (ys + 0.5 - P0["cy"]) / f * z, z], -1)
    P = (Xc - np.asarray(m["t"], np.float64)) @ np.asarray(m["R"], np.float64) - np.asarray(rv, np.float64)
    lo_p, hi_p = P.min(0), P.max(0)
    for k in kaps:
        a, b = np.asarray(k["a"], float), np.asarray(k["b"], float); rr = float(k["r"]) + AF.TOL_M
        lo, hi = np.minimum(a, b) - rr, np.maximum(a, b) + rr
        if (hi < lo_p).any() or (lo > hi_p).any(): continue
        sel = np.nonzero(np.all((P >= lo) & (P <= hi), axis=1))[0]
        if not len(sel): continue
        ab = b - a; tt = np.clip(((P[sel] - a) @ ab) / max(float(ab @ ab), 1e-12), 0.0, 1.0)
        k_ = sel[np.linalg.norm(P[sel] - (a + tt[:, None] * ab), axis=1) <= rr]
        ex[ys[k_], xs[k_]] = True
    return cv2.dilate(ex.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) if ex.any() else ex


def zeitv_anwenden(a, n, kaps, rv):
    """-> (a', n', maskierte Pixel): Widerspruchsmasken beider Seiten ohne die Zeitkapseln BEIDER Modelle (gepaart, Eingaben unveraendert)."""
    if not kaps: return a, n, 0
    ex = zeitv_ausschluss(a, kaps, rv) | zeitv_ausschluss(n, kaps, rv)
    if not ex.any(): return a, n, 0
    weg = lambda m: dict(m, bad=m["bad"] & ~ex, **({"bad_positiv": m["bad_positiv"] & ~ex} if "bad_positiv" in m else {}))
    return weg(a), weg(n), int((ex & (a["bad"] | n["bad"])).sum())


FAEDEN = int(os.environ.get("RCPARK_BESTENLISTE_FAEDEN", "0") or 0)   # 0 = automatisch (freie Kerne, hoechstens 6)


def faeden_zahl():
    if FAEDEN > 0: return FAEDEN
    try: frei = (os.cpu_count() or 4) - os.getloadavg()[0]
    except OSError: frei = 4
    return int(max(1, min(6, frei)))


def vorrechnen(auftraege, n):
    """auftraege [(Masken, cam)] ohne Cache-Eintrag: Finder-Masken PARALLEL rechnen (08.12.2026 Laufzeit). Jede Kamera ist eine reine Funktion von
    (Modell, Kamera, Foto, Himmel, Segmentierung, Wolke): Reihenfolge und Faden aendern nichts (Nachweis: Messprotokoll in Doku/projekt/betrieb/
    laufzeit-gpu.md, Ausgabe alt/neu identisch). Faeden statt Prozesse: Embree, OpenCV und torch geben die GIL frei, der Fremdverdecker (CUDA) und
    die Embree-Szenen werden geteilt (kein zweites CUDA-Netz je Prozess)."""
    if not auftraege: return
    auftraege = [tuple(x) + ((Masken.EIGEN,) if len(x) == 2 else ()) for x in auftraege]   # (Masken, cam[, Lineal kam])
    if n <= 1:
        for M, cam, kam in auftraege: M.rechnen(cam, kam)
        return
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(n) as ex:
        for f in [ex.submit(M.rechnen, cam, kam) for M, cam, kam in auftraege]: f.result()


# ---------------------------------------------------------------- Urteil (rein, ohne Rendern - Test)
def _im_kasten(p, kasten, rand=0.0):
    return all(kasten[0][i] - rand <= p[i] <= kasten[1][i] + rand for i in range(3))


def kennung(reg):
    x, y, z = reg["mitte"]; return f"bestenliste@x{x:.1f}y{y:.1f}z{z:.1f}"


def _kennung_ort(k):
    import re
    m = re.match(r"bestenliste@x(-?[\d.]+)y(-?[\d.]+)z(-?[\d.]+)", k or "")
    return [float(m.group(i)) for i in (1, 2, 3)] if m else None


def _ueberlappt(a, b, rand):
    return all(a[0][i] - rand <= b[1][i] and b[0][i] - rand <= a[1][i] for i in range(3))


def urteil(je_ref, befunde=None, melde_m=None, zeit=None):
    """je_ref: [(referenz-dict mit name/ausgenommen, regionen aus aenderung_foto_tor.regionen)] -> dict(rot, gedeckt, unter_schwelle, ausgenommen, gruppen).
    Eine Gruppe = SCHLECHTER-Regionen verschiedener Referenzen, deren Kaesten sich (bis BUENDEL_M) beruehren - EIN Eintrag je Ort."""
    AT = _AT(); melde_m = MELDE_M if melde_m is None else melde_m; B = (befunde or {}).get("befunde", [])
    import befund_status as BS
    roh = []; ausg = []
    for ref, R in je_ref:
        for r in R:
            if r["urteil"] != "schlechter": continue
            ex = next((e for e in ref.get("ausgenommen") or [] if _im_kasten(r["mitte"], e["kasten"])), None)
            if ex: ausg.append(dict(referenz=ref["name"], mitte=r["mitte"], laenge_m=r["laenge_m"], grund=ex.get("grund"), befund=ex.get("befund"))); continue
            roh.append(dict(r, referenz=ref["name"]))
    roh.sort(key=lambda r: -r["laenge_m"]); gruppen = []
    for r in roh:
        # gleicher Ort = Mitte liegt im Kasten der Kopfregion einer Gruppe (+ BUENDEL_M) und umgekehrt, aus einer ANDEREN Referenz. Beweislauf 07.12.: blosse
        # Kasten-Beruehrung verschmolz Galerie-Vordach links (r02) mit dem Phantom-Balken (r06) und wuchs ueber Ketten - zwei Befunde, eine Kennung.
        g = next((g for g in gruppen if r["referenz"] not in {x["referenz"] for x in g["regionen"]}
                  and _im_kasten(r["mitte"], g["regionen"][0]["kasten"], AT.BUENDEL_M) and _im_kasten(g["regionen"][0]["mitte"], r["kasten"], AT.BUENDEL_M)), None)
        if g is None: gruppen.append(dict(kasten=[list(r["kasten"][0]), list(r["kasten"][1])], regionen=[r])); continue
        g["regionen"].append(r)
    rot, gedeckt, unter = [], [], []
    for g in gruppen:
        h = g["regionen"][0]                                                                  # laengste Region der Gruppe traegt Ort und Kennung
        e = dict(kennung=kennung(h), mitte=h["mitte"], kasten=g["kasten"], laenge_m=h["laenge_m"], n_schlechter=h["n_schlechter"], n_besser=h["n_besser"], _kopf=h,
                 referenzen=sorted({r["referenz"] for r in g["regionen"]}), fotos_schlechter=h["fotos_schlechter"][:12], bild=h.get("bild"))
        e["text"] = (f"{e['kennung']}: SCHLECHTER als Bestenliste ({', '.join(e['referenzen'])}) z {h['mitte'][2]} m, {h['n_schlechter']} Fotos schlechter / "
                     f"{h['n_besser']} besser, {h['laenge_m']} m Kante, Kasten {g['kasten']}")
        if h["laenge_m"] < melde_m: unter.append(e); continue
        bf = next((b for b in B for k in (b.get("kennungen") or []) if (o := _kennung_ort(k)) and _im_kasten(o, g["kasten"], AT.BUENDEL_M)
                   and BS.deckt_merge(b, zeit, (befunde or {}).get("frist_h", BS.FRIST_H))), None)
        if bf: e["befund"] = bf["id"]; gedeckt.append(e)
        else: rot.append(e)
    return dict(rot=rot, gedeckt=gedeckt, unter_schwelle=unter, ausgenommen=ausg, n_gruppen=len(gruppen))


# ---------------------------------------------------------------- ZONEN-TOR (10.12.2026, Planschritt S03, Nutzer-JA: "Merge-Tor je Zone, wenn es Sinn macht")
# WARUM (gemessen 10.12.): seit 07.12. endeten 29 Kurzketten nur am Bestenliste-Tor rot (~29 h Rechenzeit, nie gemergt). Das globale Urteil oben vergleicht das
# GANZE Modell mit main1206d + eingefrorenem Stand: 16-25 geerbte Regionen (8 davon Phantome laut S01-Bildpruefung) blockierten jeden Zweig, auch einen, dessen
# STL bitgleich mit dem Vorlauf war (kurz_20261210_091653/095354). LOESUNG: mit --vorlauf_gepaart (STL des juengsten Kurzlaufs eines VORFAHR-Commits auf demselben
# Stand, tools/kette_urteil.vorlauf_waehlen) wird zusaetzlich neu gegen diesen Vorlauf gemessen (gleiche Kameras, gleiches Lineal) und je Region geurteilt:
#  ZONE = Raumbereich, den der Diff im MODELL erreicht: Dreiecke, die nur in einem der beiden STL vorkommen (aus den Daten, keine Bauteilliste), + Randband RAND_M.
#  (a) Region IN der Zone sperrt, wenn sie schlechter als der Vorlauf UND (am selben Ort) schlechter als eine Bestenliste-Referenz ist, und die Geometrie im
#      Kasten gegen beide um mehr als GEO_TOL_M abweicht (S01 10.12.: 6 von 16 Regionen 'schlechter' bei 2-4 cm p90 Geometrieabstand = Lineal-Rauschen).
#  (b) Region AUSSERHALB der Zone, schlechter als der Vorlauf: WARNT nur ('warnung_ausserhalb', Log-Zeile, ERGEBNIS-Zeile, Kurzketten-Warnung), sperrt NICHT.
#      Geometrie dort unveraendert -> Ursache Verdeckung/Lineal, nicht dieser Diff (Folgeauftrag S03 10.12.: G1/G2 sperrten mit x-7.5 y9.3 z20 bei gleicher Geometrie).
#  GEERBT = globales Rot ohne Gegenstueck gegen den Vorlauf: sperrt NICHT, steht aber vollstaendig in 'zonen_tor.geerbt' + Kurzketten-Warnung (nie verschwiegen).
#  Guard: kein/unlesbarer Vorlauf-STL -> 'zone nicht bestimmbar' -> bisheriges globales Urteil (rc wie vorher). Ohne --vorlauf_gepaart (voller Lauf) aendert
#  sich nichts (Nullbeweis tools/test_bestenliste_zonen.py). Rauschband: gleiches STL = gleiche Masken = 0 Regionen (Nullpaar per Konstruktion);
#  Regionen gegen den Vorlauf zaehlen erst ab MELDE_M wie das globale Urteil.
GEO_TOL_M = None    # = abweichungsfinder.TOL_M (Finder-Kantentoleranz, kein eigenes Lineal) - gesetzt in _zkonst()
RAND_M = None       # = abweichungsfinder.BUENDEL_M (3D-Identitaetsradius des Finders) - gesetzt in _zkonst()
GEO_DICHTE_M = 0.05  # B Abtastabstand der Oberflaeche fuer den Geometrieabstand: Fehler <= 3,5 cm << GEO_TOL_M 0,2 m
RUND_M = 1e-4        # B Rundung der Eckpunkte beim Dreiecksvergleich (0,1 mm Original = 1 um H0; float32-STL: 1e-6 relativ)


def _zkonst():
    global GEO_TOL_M, RAND_M
    if GEO_TOL_M is None: GEO_TOL_M = _AT().TOL_M
    if RAND_M is None: RAND_M = _AT().BUENDEL_M
    return GEO_TOL_M, RAND_M


def stl_dreiecke(stl, obj):
    """Dreiecke (n,3,3) im Rahmen von aenderung_foto_tor.mesh_laden (Modellrahmen der Regionen) -> (T, off)."""
    m, off = _AT().mesh_laden(stl, obj)
    return np.asarray(m.vertices, float)[np.asarray(m.faces)], off


def _schluessel(T):
    q = np.ascontiguousarray(np.round(np.asarray(T, float) / RUND_M).astype(np.int64))
    q = np.sort(q.view([("x", np.int64), ("y", np.int64), ("z", np.int64)]).reshape(q.shape[0], 3), axis=1)      # Eckreihenfolge egal
    return [r.tobytes() for r in q]


def _abtasten(T, d):
    """Punkte auf Dreiecken T (n,3,3) im Abstand <= d (Ecken + baryzentrisches Raster je nach laengster Kante)."""
    if len(T) == 0: return np.zeros((0, 3))
    e = np.max(np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2), axis=1); k = np.maximum(1, np.ceil(e / d)).astype(int); P = [T.reshape(-1, 3)]
    for kk in np.unique(k):
        if kk <= 1: continue
        S = T[k == kk]; ij = [(i, j) for i in range(kk + 1) for j in range(kk + 1 - i)]
        B = np.array([[1 - (i + j) / kk, i / kk, j / kk] for i, j in ij])
        P.append(np.einsum("bk,nkd->nbd", B, S).reshape(-1, 3))
    return np.concatenate(P)


def stl_zone(Tn, Tv):
    """Diff-Zone zweier STL (Dreiecke im selben Modellrahmen): Dreiecke, die nur in einem vorkommen -> dict(status, punkte (k,3), n_neu, n_vor, geaendert_neu,
    geaendert_vor). status 'leer' = bitgleiche Geometrie (Zone leer)."""
    kn, kv = _schluessel(Tn), _schluessel(Tv); sn, sv = set(kn), set(kv)
    an = np.array([k not in sv for k in kn], bool) if len(kn) else np.zeros(0, bool)
    av = np.array([k not in sn for k in kv], bool) if len(kv) else np.zeros(0, bool)
    P = np.concatenate([_abtasten(Tn[an], _zkonst()[1] / 2), _abtasten(Tv[av], _zkonst()[1] / 2)]) if an.any() or av.any() else np.zeros((0, 3))
    return dict(status="leer" if len(P) == 0 else "ok", punkte=P, n_neu=len(kn), n_vor=len(kv), geaendert_neu=int(an.sum()), geaendert_vor=int(av.sum()))


# ---- ZONE AUS DEM BELEGUNGSRASTER + HASHBAUM (Nutzer-Idee 10.12. abends): dieselbe Form kann anders trianguliert sein (Dreiecks-Hash = Zone ueberall), darum
# Belegung der Oberflaeche in Zellen ZELLE_M, Hash je Blatt (BLOCK^3 Zellen), innere Knoten = Hash der Kinder (Oktree). Wurzel gleich = Zone leer. Geaenderte
# Blaetter -> Zellen, die nur auf einer Seite belegt sind UND auf der anderen keinen belegten Nachbarn im Abstand TOL_ZELLEN haben (Abtast-/Triangulationsrauschen).
ZELLE_M = 0.05       # B Zellkante des Belegungsrasters (Nutzer: "z. B. 5 cm"); << GEO_TOL_M 0,2 m, Rechenzeit gemessen im Bericht S03
BLOCK = 8            # B Blattkante in Zellen (8^3 Zellen = 40 cm Wuerfel), nur Rechenaufteilung - Ergebnis davon unabhaengig (Test)
TOL_ZELLEN = 1       # B Nachbarschaft (Chebyshev, Zellen), in der eine Belegung als 'gleich' gilt: Nullpaar Neu-Triangulation (Unterteilung) gemessen S03


def _codes(idx):
    return (idx[..., 0] << 42) | (idx[..., 1] << 21) | idx[..., 2]


def belegung(T, ursprung, zelle=None):
    """Belegte Zellen der Oberflaeche (Abtastung zelle/2) -> int-Indizes (k,3), eindeutig."""
    zelle = ZELLE_M if zelle is None else zelle; T = np.asarray(T, float); C = []
    if len(T) == 0: return np.zeros((0, 3), np.int64)
    e = np.max(np.linalg.norm(T - np.roll(T, 1, axis=1), axis=2), axis=1); k = np.maximum(1, np.ceil(e / (zelle / 2))).astype(int)
    o = np.argsort(k, kind="stable"); T, k = T[o], k[o]; i0 = 0
    while i0 < len(T):                                                             # Stuecke mit gleichem Raster, <= ~2 Mio Punkte je Stueck (Speicher)
        kk = k[i0]; nb = (kk + 1) * (kk + 2) // 2; i1 = min(np.searchsorted(k, kk, side="right"), i0 + max(1, 2_000_000 // nb))
        ij = [(i, j) for i in range(kk + 1) for j in range(kk + 1 - i)]
        Bz = np.array([[1 - (i + j) / kk, i / kk, j / kk] for i, j in ij])
        P = np.einsum("bk,nkd->nbd", Bz, T[i0:i1]).reshape(-1, 3)
        C.append(np.unique(_codes(np.floor((P - ursprung) / zelle).astype(np.int64)))); i0 = i1
    c = np.unique(np.concatenate(C)); m = (1 << 21) - 1
    return np.stack([c >> 42, (c >> 21) & m, c & m], 1)


def hashbaum(idx, block=None):
    """Oktree-Hashbaum ueber belegten Zellen: -> (wurzel, blaetter {blockkoord: hash}, ebenen). Blatt = Hash der sortierten Zellcodes im Block."""
    block = BLOCK if block is None else block
    if len(idx) == 0: return hashlib.sha256(b"leer").hexdigest()[:16], {}, 0
    b = idx // block; c = _codes(idx); bc = _codes(b); o = np.lexsort((c, bc)); bc, c, b = bc[o], c[o], b[o]
    gr = np.flatnonzero(np.r_[True, bc[1:] != bc[:-1], True])
    blatt = {tuple(b[gr[i]]): hashlib.sha256(c[gr[i]:gr[i + 1]].tobytes()).hexdigest()[:16] for i in range(len(gr) - 1)}
    ebene = blatt; n = 1
    while len(ebene) > 1:
        el = {}
        for k in sorted(ebene): el.setdefault(tuple(x // 2 for x in k), []).append(f"{k}:{ebene[k]}")
        ebene = {k: hashlib.sha256("|".join(v).encode()).hexdigest()[:16] for k, v in el.items()}; n += 1
    k, h = next(iter(ebene.items()))
    return hashlib.sha256(f"{k}:{h}:{n}".encode()).hexdigest()[:16], blatt, n


def zone_raster(Tn, Tv, zelle=None, tol_zellen=None, block=None):
    """Diff-Zone aus Belegungsraster + Hashbaum -> dict wie stl_zone (status leer/ok, punkte = Mitten geaenderter Zellen im Modellrahmen) + Zaehler/Zeit."""
    from scipy.spatial import cKDTree
    zelle = ZELLE_M if zelle is None else zelle; tol = TOL_ZELLEN if tol_zellen is None else tol_zellen; block = BLOCK if block is None else block
    t0 = time.time(); Tn = np.asarray(Tn, float); Tv = np.asarray(Tv, float)
    lo = np.min([x.reshape(-1, 3).min(0) for x in (Tn, Tv) if len(x)], axis=0); ursprung = np.floor(lo / zelle) * zelle - zelle
    A, B = belegung(Tn, ursprung, zelle), belegung(Tv, ursprung, zelle); t_bel = time.time() - t0
    wa, ba, ne = hashbaum(A, block); wb, bb, _ = hashbaum(B, block); t_baum = time.time() - t0 - t_bel
    info = dict(zelle_m=zelle, tol_zellen=tol, block=block, zellen_neu=len(A), zellen_vor=len(B), blaetter=len(set(ba) | set(bb)), ebenen=ne,
                wurzel_neu=wa, wurzel_vor=wb, n_neu=len(Tn), n_vor=len(Tv), geaendert_neu=0, geaendert_vor=0, art="raster")
    if wa == wb:
        return dict(info, status="leer", punkte=np.zeros((0, 3)), blaetter_geaendert=0, zellen_geaendert=0, sekunden=dict(belegung=round(t_bel, 2), baum=round(t_baum, 2)))
    bg = np.array([k for k in set(ba) | set(bb) if ba.get(k) != bb.get(k)], np.int64).reshape(-1, 3)
    D = np.array(np.meshgrid(*[[-1, 0, 1]] * 3)).T.reshape(-1, 3)
    c_g = _codes(bg); c_nb = np.unique(_codes(np.clip((bg[:, None, :] + D[None]).reshape(-1, 3), 0, None)))
    def in_blaettern(X, ring):                                                     # Zellen der geaenderten Blaetter (+ Nachbarblaetter fuer die Gegenseite)
        if len(X) == 0: return X
        return X[np.isin(_codes(X // block), c_nb if ring else c_g)]
    def nur(X, Y):
        Xg, Yr = in_blaettern(X, False), in_blaettern(Y, True)
        if len(Xg) == 0: return Xg
        if len(Yr) == 0: return Xg
        d, _ = cKDTree(Yr).query(Xg, p=np.inf, distance_upper_bound=tol + 0.5)
        return Xg[~np.isfinite(d)]
    gA, gB = nur(A, B), nur(B, A); G = np.concatenate([gA, gB])
    P = (G + 0.5) * zelle + ursprung
    return dict(info, status="leer" if len(P) == 0 else "ok", punkte=P, blaetter_geaendert=len(bg), zellen_geaendert=len(G), geaendert_neu=len(gA), geaendert_vor=len(gB),
                sekunden=dict(belegung=round(t_bel, 2), baum=round(t_baum, 2), gesamt=round(time.time() - t0, 2)))


def in_zone(zone, kasten, rand=None):
    rand = _zkonst()[1] if rand is None else rand
    P = zone["punkte"]
    if len(P) == 0: return False
    lo = np.asarray(kasten[0], float) - rand; hi = np.asarray(kasten[1], float) + rand
    return bool(np.any(np.all((P >= lo) & (P <= hi), axis=1)))


def geo_abstand(Ta, Tb, kasten, rand=None, d=None):
    """Geometrieabstand zweier Modelle IM KASTEN (+rand): p90 der Abstaende der Oberflaechenpunkte beider Seiten zur jeweils anderen (Abtastung d).
    -> float (inf = Geometrie nur auf einer Seite, 0.0 = keine Geometrie im Kasten)."""
    from scipy.spatial import cKDTree
    rand = _zkonst()[1] if rand is None else rand; d = GEO_DICHTE_M if d is None else d
    lo = np.asarray(kasten[0], float) - rand; hi = np.asarray(kasten[1], float) + rand

    def teil(T):
        if len(T) == 0: return np.zeros((0, 3))
        m = np.all((T.max(1) >= lo) & (T.min(1) <= hi), axis=1)
        P = _abtasten(T[m], d); return P[np.all((P >= lo) & (P <= hi), axis=1)]
    A, B = teil(Ta), teil(Tb)
    if len(A) == 0 and len(B) == 0: return 0.0
    if len(A) == 0 or len(B) == 0: return float("inf")
    da, _ = cKDTree(B).query(A); db, _ = cKDTree(A).query(B)
    return float(np.percentile(np.concatenate([da, db]), 90))


def zonen_urteil(E, regionen_gepaart, zone_fn, geo_fn, melde_m=None, tol=None):
    """REIN (Test): E = globales urteil() (rot/gedeckt/unter_schwelle), regionen_gepaart = aenderung_foto_tor.regionen neu gegen den gepaarten Vorlauf,
    zone_fn(kasten) -> bool (Kasten + Randband beruehrt die Diff-Zone), geo_fn(kasten, referenzname) -> Geometrieabstand neu<->Referenz im Kasten (m).
    -> dict(rot, geerbt, nur_vorlauf, unter_tol, unter_schwelle_vorlauf). rot = sperrende Eintraege (Felder wie urteil()['rot'] + zone/grund)."""
    AT = _AT(); melde_m = MELDE_M if melde_m is None else melde_m; tol = _zkonst()[0] if tol is None else tol
    G = [g for g in regionen_gepaart if g.get("urteil") == "schlechter"]
    rot, nur_vor, unter_tol, unter_v, warn_b, getroffen = [], [], [], [], [], set()
    besser_v = []                                                                     # 17.12.2026 P0-C: gepaart BESSER in der Zone (kette_urteil.gepaart_regionen_urteil)
    glob = list(E.get("rot") or []) + list(E.get("gedeckt") or [])

    def eintrag(g, zone, grund, **x):
        e = dict(kennung=kennung(g), mitte=g["mitte"], kasten=g["kasten"], laenge_m=g["laenge_m"], n_schlechter=g["n_schlechter"], n_besser=g["n_besser"],
                 referenzen=["vorlauf_gepaart"], fotos_schlechter=list(g.get("fotos_schlechter") or [])[:12], zone=zone, grund=grund, _g=g, **x)
        e["text"] = (f"{e['kennung']}: ZONEN-TOR {grund} - {g['n_schlechter']} Fotos schlechter / {g['n_besser']} besser als der gepaarte Vorlauf, "
                     f"{g['laenge_m']} m Kante, Kasten {g['kasten']}"); return e
    for g in sorted(G, key=lambda r: -r["laenge_m"]):
        if g["laenge_m"] < melde_m: unter_v.append(eintrag(g, None, f"unter Meldeschwelle {melde_m} m")); continue
        z = bool(zone_fn(g["kasten"]))
        if not z:
            warn_b.append(eintrag(g, False, "(b) AUSSERHALB der Zone schlechter als der Vorlauf (Geometrie dort unveraendert: Verdeckung/Lineal pruefen) - warnt, sperrt nicht")); continue
        gv = geo_fn(g["kasten"], "vorlauf_gepaart")
        if gv <= tol: unter_tol.append(eintrag(g, True, f"Geometrie im Kasten nur {gv:.3f} m vom Vorlauf (<= TOL_M {tol} m) - Lineal-Rauschen, sperrt nicht", geo_vorlauf_m=round(gv, 3))); continue
        ref_tr = [h for h in glob if _ueberlappt(h["kasten"], g["kasten"], AT.BUENDEL_M)]
        geo_r = {}
        for h in ref_tr:
            for rn in h.get("referenzen") or []:
                if rn not in geo_r: geo_r[rn] = geo_fn(h["kasten"], rn)
        echt = [h for h in ref_tr if any(geo_r[rn] > tol for rn in h.get("referenzen") or [])]
        for h in ref_tr: getroffen.add(h["kennung"])
        if echt:
            rot.append(eintrag(g, True, f"(a) IN der Zone schlechter als Vorlauf UND Bestenliste ({', '.join(sorted({r for h in echt for r in h['referenzen']}))}; "
                                        f"{', '.join(h['kennung'] for h in echt)})", geo_vorlauf_m=round(gv, 3), geo_referenz_m={k: round(v, 3) for k, v in geo_r.items()},
                               bestenliste=[h["kennung"] for h in echt]))
        else:
            nur_vor.append(eintrag(g, True, "IN der Zone schlechter als der Vorlauf, aber nicht schlechter als die Bestenliste" + (" (Geometrie dort <= TOL_M gleich der Referenz)" if ref_tr else ""),
                                   geo_vorlauf_m=round(gv, 3), geo_referenz_m={k: round(v, 3) for k, v in geo_r.items()}))
    geerbt = []
    for h in E.get("rot") or []:
        if h["kennung"] in {k for e in rot for k in e.get("bestenliste") or []}: continue
        x = {k: v for k, v in h.items() if not k.startswith("_")}
        x["zone"] = bool(zone_fn(h["kasten"]))
        x["grund_geerbt"] = ("gegen den gepaarten Vorlauf nicht schlechter (Fehler stammt nicht aus diesem Diff)" if h["kennung"] not in getroffen
                             else "am Ort schlechter als der Vorlauf, aber Geometrie <= TOL_M bzw. nur Lineal-Rauschen")
        geerbt.append(x)
    for g in sorted((g for g in regionen_gepaart if g.get("urteil") == "besser"), key=lambda r: (-r["laenge_m"], tuple(r["mitte"]))):
        if g["laenge_m"] >= melde_m and zone_fn(g["kasten"]):                      # ausserhalb der Zone: Geometrie gleich -> Lineal/Verdeckung, kein Gewinn
            e = eintrag(g, True, "gepaart BESSER als der Vorlauf in der Zone"); e["referenzen"] = ["vorlauf_gepaart"]; besser_v.append(e)
    return dict(rot=rot, geerbt=geerbt, nur_vorlauf=nur_vor, unter_tol=unter_tol, unter_schwelle_vorlauf=unter_v, warnung_ausserhalb=warn_b, besser_vorlauf=besser_v)


# ---------------------------------------------------------------- Pruefen
def kameras_fehlen_grund(objp, obj, root):
    """07.12.2026 TOR129: Grund, warum keine Kamera da ist - statt nacktem 'keine Kameras' (Tor stumm in jeder Agenten-Kurzkette: objekt.json eines
    Worktrees ohne SfM-Daten, messprotokoll/K-*.json sind nicht in git). Steht hier und nicht in fotokanten_tor (LINEAL: Aenderung = Cache neu)."""
    import glob
    od = os.path.dirname(os.path.abspath(objp)); K = glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))
    fd = os.path.join(root, obj.get("fotos_dir") or "?"); nf = len(os.listdir(fd)) if os.path.isdir(fd) else None
    return (f"{len(K)} K-*.json in {os.path.join(od, 'messprotokoll')}, Fotoordner {fd} " + (f"mit {nf} Dateien" if nf is not None else "FEHLT")
            + (" - objekt.json ohne SfM-Daten (Worktree?): objekt.json des eingefrorenen Stands (Teilbau-Kopie) bzw. des Haupt-Checkouts uebergeben"
               if not K or nf is None else " - keine Kamera mit Guete 'gut' und Foto bzw. keine mit Modell im Bild"))


def referenzen_fuer(objp, liste=None, vorlauf=None):
    """Bestenliste + optional Vorlauf (doppelte STL per sha nur einmal)."""
    obj_name = os.path.basename(os.path.dirname(objp))
    L = liste_laden(liste or os.path.join(os.path.dirname(objp), "bestand", "bestenliste.json"))
    refs = [dict(r) for r in L.get("referenzen") or [] if os.path.isfile(r.get("stl", ""))]
    fehlt = [r.get("name") for r in L.get("referenzen") or [] if not os.path.isfile(r.get("stl", ""))]
    if vorlauf and os.path.isfile(vorlauf):
        sv = _sha_datei(vorlauf)
        if not any(_sha_datei(r["stl"]) == sv for r in refs): refs.append(dict(name="vorlauf", stl=os.path.abspath(vorlauf), grund="Vorlauf/eingefrorener Stand"))
    return refs, fehlt, obj_name


def pruefen(a):
    t0 = time.time(); AT = _AT(); AF = AT.AF
    AF.KANTENTIEFE = False
    objp = os.path.abspath(a.objekt); obj = json.load(open(objp))
    if not os.path.isfile(a.neu): print(f"KEIN URTEIL: {a.neu} fehlt"); return 2
    refs, fehlt, obj_name = referenzen_fuer(objp, a.liste, a.vorlauf)
    for n in fehlt: print(f"BESTENLISTE WARNUNG: Referenz {n} - STL fehlt (Platte?) - zaehlt nicht", flush=True)
    if not refs: print("KEIN URTEIL: keine Referenz (Bestenliste leer und kein --vorlauf)"); return 2
    mN, _ = AT.mesh_laden(a.neu, obj)
    # 10.12.2026 (1210e -> 1210f, Kamera vf_001 kippte an ABDECK_ANTEIL je STL): Kamerasatz = Vereinigung der Wahl an neu + allen Referenzen (aenderung_foto_tor.kameras_gepaart)
    mR_ = [AT.mesh_laden(r["stl"], obj)[0] for r in refs]
    U = AT.umgebung(objp, obj, mN, a.kameras, a.seg_dir, a.himmel_dir, a.root, a.wolke, weitere=mR_); del mR_
    if U is None:                                                                            # 07.12.2026 TOR129: Grund nennen (Worktree ohne SfM-Daten)
        print("KEIN URTEIL: keine Kameras - " + kameras_fehlen_grund(objp, obj, a.root or os.path.dirname(os.path.dirname(os.path.dirname(objp))))); return 2
    del mN
    weg_ = [x for x in (os.environ.get("RCPARK_BESTENLISTE_OHNE_FOTOS") or "").split(",") if x]   # 17.12.2026 P0-C: NUR Nullkontrolle (Fotos weg), laut im Log
    if weg_:
        n0_ = len(U["kams"]); U = dict(U, kams=[c for c in U["kams"] if str(c.get("nr")) not in weg_])
        print(f"NULLKONTROLLE RCPARK_BESTENLISTE_OHNE_FOTOS: {n0_ - len(U['kams'])} von {len(weg_)} Fotos aus dem Kamerasatz genommen ({n0_} -> {len(U['kams'])})", flush=True)
    cache = None if a.ohne_cache else CACHE
    N = Masken(a.neu, obj, U, a.breite, cache=cache, objname=obj_name); RM = [Masken(r["stl"], obj, U, a.breite, cache=cache, objname=obj_name) for r in refs]
    ZG = zonen_vorbereiten(getattr(a, "vorlauf_gepaart", None), a.neu)                      # S03 Zonen-Tor: None = nicht verlangt (voller Lauf, altes Urteil)
    if ZG and ZG.get("rendern"): RM.append(Masken(ZG["stl"], obj, U, a.breite, cache=cache, objname=obj_name))   # gleiche Kameras U (Wahl nur aus neu + Bestenliste)
    print(f"bestenliste_tor: neu {a.neu}, {len(refs)} Referenz(en) {[r['name'] for r in refs]}, {len(U['kams'])}/{U['n_alle']} Kameras", flush=True)
    # 17.12.2026 P-N: Zeitkapseln (Zeiger je Ebene) aller verglichenen Staende, wie der Finder ausgenommen (zeitv_anwenden nach dem Cache)
    ZK, zk_info = zeitv_fuer_stls([a.neu] + [r["stl"] for r in refs] + ([ZG["stl"]] if ZG and ZG.get("rendern") else []), obj_name) if ZEITV_AN else ([], dict(aus="RCPARK_BESTENLISTE_ZEITV=0"))
    zk_info["px"] = 0; zk_info["fotos"] = set()
    print(f"  zeitveraenderlich: {zk_info.get('kapseln', 0)} Kapseln aus {len(zk_info.get('elemente', []))} Elementen - dort misst das Tor nicht (wie der Finder)", flush=True)
    fotos = [[] for _ in RM]; gruende = {}; rv = U["rv"]; kam_nr = {}; ungepaart = {}
    kams = [c for c in U["kams"] if np.linalg.norm(np.asarray(c["k"].get("rahmen_verschiebung") or [0, 0, 0], float) - rv) <= 1e-6]
    ids = {id(c) for c in kams}
    for c in U["kams"]:
        if id(c) not in ids: gruende[c["nr"]] = "anderer Rahmen"
    nf = faeden_zahl() if a.faeden is None else max(1, a.faeden); t_r = 0.0; t_v = 0.0
    print(f"  {nf} Faeden fuer fehlende Masken", flush=True)
    blk = max(4, 3 * nf)                                                                     # Bloecke: Speicher begrenzt (gepackte Masken nur je Block im RAM)
    for b0 in range(0, len(kams), blk):
        B_ = kams[b0:b0 + blk]; t1 = time.time()
        # S2 (10.12.2026, 030824 -> 040357: kam_px je STL koppelte die Westecke 43 -> 129 m an die Haube): GEPAARTES LINEAL - zuerst die Referenzen mit
        # eigenem Kamerarauschen (fest, Cache wie bisher), dann das neue Modell je Foto mit dem kam_px JEDER Referenz (gleiche Werte = ein Rendern).
        vorrechnen([(M, c) for c in B_ for M in RM if not M.vorhanden(c)], nf)
        lin = {}                                                                             # nr -> [Lineal je Referenz | None wenn Referenz ohne Messung]
        for c in B_:
            L = []
            for M in RM:
                m, _ = M.holen(c); L.append(None if m is None else (AT.lineal_der_referenz(m),))
            lin[c["nr"]] = L
        auftr = {}
        for c in B_:
            for x in lin[c["nr"]]:
                if x is not None and not N.vorhanden(c, x[0]): auftr[(c["nr"], _kam_kennung(x[0]))] = (N, c, x[0])
        vorrechnen(list(auftr.values()), nf)
        t_r += time.time() - t1; t1 = time.time()
        for cam in B_:                                                                       # Vergleich und Reihenfolge der Ergebnisse wie bisher (seriell)
            gemessen = False; g_neu = None
            for i, M in enumerate(RM):
                x = lin[cam["nr"]][i]
                if x is None: continue
                m, _ = M.holen(cam); n, g = N.holen(cam, x[0])
                if n is None: g_neu = g_neu or g; continue
                gemessen = True; kam_nr[cam["nr"]] = cam
                m, n, zpx = zeitv_anwenden(m, n, ZK, rv)
                if zpx: zk_info["px"] += zpx; zk_info["fotos"].add(cam["nr"])
                r, _ = AT.masken_vergleich(cam["nr"], m, n, rv, mit_bild=False); fotos[i].append(r)
                if r.get("lineal_ungepaart"): ungepaart[cam["nr"]] = r.get("kam_px")
            if not gemessen:
                if g_neu is not None: gruende[cam["nr"]] = f"neu: {g_neu}"
                elif all(x is None for x in lin[cam["nr"]]): gruende[cam["nr"]] = "keine Referenz misst dieses Foto"
        for M in [N] + RM:
            for c in B_:
                if M.dir:
                    for k_ in [k_ for k_ in M.mem if k_[0] == c["nr"]]: M.mem.pop(k_, None)  # mit Cache: Platte haelt sie (Bilder laden nach)
        t_v += time.time() - t1
    print(f"  Masken rechnen {t_r:.0f} s ({nf} Faeden), Vergleich {t_v:.0f} s", flush=True)
    je_ref = [(ref, AT.regionen(F)) for ref, F in zip(refs, fotos)]
    BF = json.load(open(a.befunde)) if a.befunde and os.path.exists(a.befunde) else {"befunde": []}
    E = urteil(je_ref, BF, a.melde_m)
    Z = None
    if ZG is not None:
        Z = zonen_auswerten(ZG, E, AT.regionen(fotos[-1]) if ZG.get("rendern") else [], a.neu, obj, refs, a.melde_m)
        print(f"ZONEN-TOR: {Z['zeile']}", flush=True)
    t_mess = time.time() - t0
    os.makedirs(os.path.join(a.aus, "bilder"), exist_ok=True)
    def bild_fuer(reg, MR, pfad):
        masken = {}
        for nr in reg["fotos_schlechter"]:
            if nr not in kam_nr or len(masken) >= 6: continue
            m, _ = MR.holen(kam_nr[nr]); n, _ = N.holen(kam_nr[nr], AT.lineal_der_referenz(m)) if m is not None else (None, None)
            im, _ = AF.foto_arbeit(kam_nr[nr], a.breite)
            if n is None or m is None or im is None: continue
            import cv2; n["im"] = cv2.imencode(".jpg", im)[1]
            m, n, _ = zeitv_anwenden(m, n, ZK, rv)                                         # 17.12.: Bild misst wie das Urteil
            _, mk = AT.masken_vergleich(nr, m, n, rv)
            if mk: masken[nr] = mk
        AT.bild(reg, masken, pfad); return pfad
    for i, e in enumerate((E["rot"] + E["gedeckt"])[:a.bilder]):                       # Bild je Eintrag: gegen die Referenz mit der laengsten Region dort
        reg = e["_kopf"]; ri = next(j for j, r in enumerate(refs) if r["name"] == reg["referenz"])
        e["bild"] = bild_fuer(reg, RM[ri], os.path.join(a.aus, "bilder", f"b{i + 1:02d}.jpg"))
    if Z is not None and Z["aktiv"] and ZG.get("rendern"):                                  # S03: Bild je sperrender Zonen-Region (FOTO | VORLAUF | NEU)
        for i, e in enumerate(Z["rot"][:a.bilder]):
            e["bild"] = bild_fuer(e["_g"], RM[-1], os.path.join(a.aus, "bilder", f"z{i + 1:02d}.jpg")); e["text"] += f" -> {e['bild']}"
        for i, e in enumerate((Z.get("warnung_ausserhalb") or [])[:a.bilder]):           # (b) warnt nur, Bild trotzdem (Verdeckung/Lineal am Foto pruefen)
            e["bild"] = bild_fuer(e["_g"], RM[-1], os.path.join(a.aus, "bilder", f"w{i + 1:02d}.jpg")); e["text"] += f" -> {e['bild']}"
    if Z is not None:
        bk = {e["kennung"]: e.get("bild") for e in E["rot"]}
        for e in Z.get("geerbt") or []: e["bild"] = bk.get(e["kennung"])
        for k_ in ("rot", "nur_vorlauf", "unter_tol", "unter_schwelle_vorlauf", "warnung_ausserhalb", "besser_vorlauf"):
            for e in Z.get(k_) or []: e.pop("_g", None)
    for e in E["rot"]: e["text"] += f" -> {e.get('bild')}"
    for e in E["rot"] + E["gedeckt"] + E["unter_schwelle"]: e.pop("_kopf", None)
    erg = dict(werkzeug="tools/bestenliste_tor.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), neu=os.path.abspath(a.neu),
               referenzen=[dict(name=r["name"], stl=r["stl"], ausgenommen=len(r.get("ausgenommen") or [])) for r in refs], referenzen_fehlen=fehlt,
               kameras=len(U["kams"]), messgeraet=messgeraet_kennung(U, a.neu), fotos_neu=len(kam_nr), nicht=gruende, lineal_ungepaart=ungepaart, melde_m=a.melde_m if a.melde_m is not None else MELDE_M,
               rot=E["rot"], gedeckt=E["gedeckt"], unter_schwelle=E["unter_schwelle"], ausgenommen=E["ausgenommen"],
               regionen_je_referenz={r["name"]: [x for x in R if x["urteil"] == "schlechter"][:40] for r, R in je_ref},
               cache=dict(neu_treffer=N.treffer, neu_gerechnet=N.neu, ref_treffer=sum(M.treffer for M in RM), ref_gerechnet=sum(M.neu for M in RM),
                          render_treffer=sum(M.render_treffer for M in [N] + RM), render_schluessel=RENDER_AN),
               laufzeit_s=round(time.time() - t0, 1), laufzeit_messung_s=round(t_mess, 1),
               zeitveraenderlich=dict(zk_info, fotos=len(zk_info["fotos"])))                 # 17.12.: nie still (Kapseln, Quellen, maskierte Pixel)
    if Z is not None:                                                                        # S03: nur mit --vorlauf_gepaart; ohne bleibt die Datei wie bisher
        erg["zonen_tor"] = {k: v for k, v in Z.items() if k != "rot"}
        if Z["aktiv"]: erg["rot_global"] = erg["rot"]; erg["rot"] = Z["rot"]                  # 'rot' = sperrendes Urteil (merge_sperre/rot_inventar), global bleibt sichtbar
    for f in ("fotos_schlechter",):
        for x in erg["regionen_je_referenz"].values():
            for r in x: r[f] = r[f][:12]; r.pop("fotos_besser", None)
    json.dump(erg, open(os.path.join(a.aus, "bestenliste_tor.json"), "w"), indent=1, ensure_ascii=False)
    if a.audit:
        os.makedirs(a.audit, exist_ok=True); shutil.copy(os.path.join(a.aus, "bestenliste_tor.json"), os.path.join(a.audit, "bestenliste_tor.json"))
    if Z is not None and Z["aktiv"]:
        for e in Z["rot"]: print(f"BESTENLISTE RUECKSCHRITT (Zonen-Tor) {e['text']}", flush=True)
        for e in Z["geerbt"]: print(f"BESTENLISTE GEERBT (sperrt nicht, Zonen-Tor) {e['text']}", flush=True)
        for e in Z.get("warnung_ausserhalb") or []: print(f"BESTENLISTE WARNUNG AUSSERHALB (sperrt nicht, Zonen-Tor) {e['text']}", flush=True)
    else:
        for e in E["rot"]: print(f"BESTENLISTE RUECKSCHRITT {e['text']}", flush=True)
    for e in E["gedeckt"]: print(f"BESTENLISTE GEDECKT ({e['befund']}) {e['text']}", flush=True)
    if ungepaart: print(f"WARNUNG LINEAL UNGEPAART: {len(ungepaart)} Fotos mit verschiedenem kam_px Referenz/neu - dort nicht gepaart", flush=True)
    n_rot = (f"{len(Z['rot'])} ROT (Zonen-Tor; global {len(E['rot'])}, {len(Z.get('geerbt') or [])} geerbt, "   # Zeile = sperrendes Urteil wie rc/JSON
             f"{len(Z.get('warnung_ausserhalb') or [])} Warnung ausserhalb)"
             if Z is not None and Z["aktiv"] else f"{len(E['rot'])} ROT")
    print(f"ERGEBNIS bestenliste_tor: {n_rot}, {len(E['gedeckt'])} gedeckt, {len(E['unter_schwelle'])} unter Meldeschwelle {erg['melde_m']} m, "
          f"{len(E['ausgenommen'])} ausgenommen; Referenzen {[r['name'] for r in refs]}; Cache neu {N.treffer}/{N.treffer + N.neu}, Referenzen "
          f"{erg['cache']['ref_treffer']}/{erg['cache']['ref_treffer'] + erg['cache']['ref_gerechnet']}, Render-Index {erg['cache']['render_treffer']} ({'an' if RENDER_AN else 'aus'}); {erg['laufzeit_s']:.0f} s -> {os.path.join(a.aus, 'bestenliste_tor.json')}", flush=True)
    if Z is not None and Z["aktiv"]: return 5 if Z["rot"] else 0
    return 5 if E["rot"] else 0


def zonen_vorbereiten(stl_v, neu):
    """S03: None = Zonen-Tor nicht verlangt. Sonst dict(stl, rendern, grund): rendern False, wenn das gepaarte STL fehlt (-> Rueckfall global) oder
    bitgleich mit dem neuen ist (Zone leer, keine Messung noetig)."""
    if stl_v is None: return None
    if not os.path.isfile(stl_v): return dict(stl=stl_v, rendern=False, fehlt=True, grund=f"gepaarter Vorlauf-STL fehlt ({stl_v})")
    if _sha_datei(stl_v) == _sha_datei(neu): return dict(stl=os.path.abspath(stl_v), rendern=False, gleich=True, grund="STL bitgleich mit dem gepaarten Vorlauf")
    return dict(stl=os.path.abspath(stl_v), rendern=True, grund="")


def zonen_auswerten(ZG, E, regionen_gepaart, neu, obj, refs, melde_m=None):
    """S03: Zone aus den STL, Urteil je Region. Guard: Zone nicht bestimmbar -> aktiv False (Rueckfall auf das globale Urteil E, laut)."""
    tol, rand = _zkonst(); basis = dict(vorlauf_gepaart=ZG["stl"], geo_tol_m=tol, rand_m=rand, rot_global_n=len(E["rot"]))
    if ZG.get("fehlt"):
        return dict(basis, aktiv=False, rot=E["rot"], geerbt=[], zeile=f"ZONE NICHT BESTIMMBAR ({ZG['grund']}) - globales Bestenliste-Urteil gilt ({len(E['rot'])} ROT)")
    if ZG.get("gleich"):
        U = zonen_urteil(E, [], lambda k: False, lambda k, r: float("inf"), melde_m, tol)
        return dict(basis, **U, aktiv=True, zone=dict(status="leer", geaendert_neu=0, geaendert_vor=0),
                    zeile=f"Zone leer ({ZG['grund']}): 0 ROT, {len(U['geerbt'])} geerbt (sperren nicht, Liste zonen_tor.geerbt); global waeren {len(E['rot'])} ROT")
    try:
        Tn, on = stl_dreiecke(neu, obj); Tv, ov = stl_dreiecke(ZG["stl"], obj)
        try: Zo = zone_raster(Tn, Tv)                                                         # bevorzugt: Belegungsraster + Hashbaum (Daten, triangulationsfest)
        except Exception as e_r:                                                              # Rueckfall 1: Dreiecks-Diff (strenger: jede Neu-Triangulation = Zone)
            Zo = dict(stl_zone(Tn, Tv), art="dreiecke", raster_fehler=f"{type(e_r).__name__}: {str(e_r)[:120]}")
        T = {"vorlauf_gepaart": Tv}; RS = {r["name"]: r["stl"] for r in refs}

        def geo(k, rn):
            if rn not in T:
                if rn not in RS: return float("inf")                                          # unbekannte Referenz: nie als 'gleich' werten
                T[rn] = stl_dreiecke(RS[rn], obj)[0]
            return geo_abstand(Tn, T[rn], k)
        U = zonen_urteil(E, regionen_gepaart, lambda k: in_zone(Zo, k), geo, melde_m, tol)
    except Exception as e:
        return dict(basis, aktiv=False, rot=E["rot"], geerbt=[], zeile=f"ZONE NICHT BESTIMMBAR ({type(e).__name__}: {str(e)[:160]}) - globales Bestenliste-Urteil gilt ({len(E['rot'])} ROT)")
    zone = dict({k: v for k, v in Zo.items() if k != "punkte"}, n_punkte=len(Zo["punkte"]),
                kasten=[Zo["punkte"].min(0).round(2).tolist(), Zo["punkte"].max(0).round(2).tolist()] if len(Zo["punkte"]) else None,
                rahmen_versatz_m=round(float(np.linalg.norm(np.asarray(on) - np.asarray(ov))), 4))
    return dict(basis, **U, aktiv=True, zone=zone,
                zeile=(f"{len(U['rot'])} ROT (Zone {Zo.get('art')}: {Zo['geaendert_neu']}/{Zo['geaendert_vor']} "
                       f"{'Zellen' if Zo.get('art') == 'raster' else 'Dreiecke'} neu/Vorlauf geaendert),{len(U['geerbt'])} geerbt (sperren nicht), "
                       f"{len(U['warnung_ausserhalb'])} Warnung ausserhalb (sperrt nicht), {len(U['nur_vorlauf'])} nur gegen Vorlauf, {len(U['unter_tol'])} unter TOL_M, {len(U['unter_schwelle_vorlauf'])} unter Meldeschwelle; global waeren {len(E['rot'])} ROT"))


# ---------------------------------------------------------------- Pflege der Liste
def aufnehmen(obj_name, name, stl, grund, root=None, ablage=ABLAGE, finder=None):
    if len((grund or "").strip()) < 10: print("aufnehmen nur mit --grund (Beleg: Lauf, Bild neben Bestand angesehen)"); return 2
    p = liste_pfad(obj_name, root); L = liste_laden(p); sha = _sha_datei(stl)
    if any(r.get("sha") == sha for r in L["referenzen"]):
        print(f"{stl} (sha {sha}) steht schon in der Bestenliste")
        finder_bezug_einfrieren(os.path.dirname(os.path.dirname(p)), finder or stl, stl, f"Bestenliste (schon drin) {name}: {grund.strip()}"); return 0
    ziel = os.path.join(ablage, obj_name, "bestenliste", f"{name}_{sha}.stl"); os.makedirs(os.path.dirname(ziel), exist_ok=True)
    if not os.path.exists(ziel): shutil.copy2(stl, ziel)
    L["referenzen"].append(dict(name=name, stl=ziel, sha=sha, quelle=os.path.abspath(stl), seit=time.strftime("%Y-%m-%d %H:%M"), grund=grund.strip(), ausgenommen=[]))
    os.makedirs(os.path.dirname(p), exist_ok=True); json.dump(L, open(p, "w"), indent=1, ensure_ascii=False)
    print(f"Bestenliste {obj_name}: {name} aufgenommen ({ziel})")
    finder_bezug_einfrieren(os.path.dirname(os.path.dirname(p)), finder or stl, stl, f"Bestenliste aufnehmen {name}: {grund.strip()}")
    return 0


def finder_bezug_einfrieren(obj_dir, quelle, stl, grund):
    """09.12.2026 S2/WER163: beim Einfrieren eines Stands in die Bestenliste auch den Finder-Bezug (bestand/finder_bezug.json) aus der Finder-Liste
    DESSELBEN Laufs/STL schreiben (tools/restkarte_vergleich.py bezug_schreiben). Verweigert = laute Zeile, der alte Bezug bleibt. -> rc."""
    import restkarte_vergleich as RV
    rc, z = RV.bezug_schreiben(obj_dir, quelle, stl, grund); print(z, flush=True); return rc


def ausnehmen(obj_name, name, kasten, grund, befund=None, root=None):
    if len((grund or "").strip()) < 10: print("ausnehmen nur mit --grund (Beleg: Bild/Messung, dass der neuere Stand dort gleich gut oder besser ist)"); return 2
    p = liste_pfad(obj_name, root); L = liste_laden(p); r = next((x for x in L["referenzen"] if x["name"] == name), None)
    if r is None: print(f"Referenz {name} nicht in {p}"); return 2
    k = [float(x) for x in kasten.split(",")]
    if len(k) != 6: print("--kasten x0,y0,z0,x1,y1,z1"); return 2
    r.setdefault("ausgenommen", []).append(dict(kasten=[k[:3], k[3:]], grund=grund.strip(), befund=befund, seit=time.strftime("%Y-%m-%d %H:%M")))
    json.dump(L, open(p, "w"), indent=1, ensure_ascii=False); print(f"{name}: Kasten {k} ausgenommen"); return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0]); sp = ap.add_subparsers(dest="befehl", required=True)
    p = sp.add_parser("pruefen"); p.add_argument("objekt"); p.add_argument("--neu", required=True); p.add_argument("--aus", required=True)
    p.add_argument("--vorlauf"); p.add_argument("--liste"); p.add_argument("--audit"); p.add_argument("--kameras", type=int, default=0)
    p.add_argument("--breite", type=int, default=None); p.add_argument("--seg_dir"); p.add_argument("--himmel_dir"); p.add_argument("--root"); p.add_argument("--wolke")
    p.add_argument("--bilder", type=int, default=12); p.add_argument("--melde_m", type=float); p.add_argument("--ohne_cache", action="store_true")
    p.add_argument("--faeden", type=int, default=None, help="Faeden fuer fehlende Masken (Standard: freie Kerne, hoechstens 6; 1 = seriell wie vor 08.12.)")
    p.add_argument("--befunde", default=os.path.join(HIER, "befunde_status.json"))
    p.add_argument("--vorlauf_gepaart", help="S03 Zonen-Tor: STL des Kurzlaufs eines Vorfahr-Commits auf demselben Stand (kette_urteil.vorlauf_waehlen); ohne = globales Urteil")
    q = sp.add_parser("liste"); q.add_argument("objekt")
    q = sp.add_parser("aufnehmen"); q.add_argument("objekt"); q.add_argument("name"); q.add_argument("stl"); q.add_argument("--grund", required=True)
    q.add_argument("--finder", help="Finder-Liste (abweichungen.json mit restkarte) zu diesem STL; Standard: finder/liste des Laufs, in dem das STL liegt")
    q = sp.add_parser("ausnehmen"); q.add_argument("objekt"); q.add_argument("name"); q.add_argument("--kasten", required=True); q.add_argument("--grund", required=True); q.add_argument("--befund")
    a = ap.parse_args(argv)
    if a.befehl == "pruefen":
        if a.breite is None: a.breite = _AT().AF.BREITE
        return pruefen(a)
    if a.befehl == "liste":
        L = liste_laden(liste_pfad(a.objekt))
        for r in L["referenzen"]: print(f"{r['name']:12} {r.get('seit', '?')} {'OK ' if os.path.isfile(r['stl']) else 'FEHLT'} ausgenommen {len(r.get('ausgenommen') or [])}  {r['grund'][:80]}")
        return 0
    if a.befehl == "aufnehmen": return aufnehmen(a.objekt, a.name, a.stl, a.grund, finder=a.finder)
    return ausnehmen(a.objekt, a.name, a.kasten, a.grund, a.befund)


if __name__ == "__main__":
    sys.exit(main())
