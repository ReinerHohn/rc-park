#!/usr/bin/env python3
"""foto_stoermaske.py - STOERMASKE JE KALIBRIERTEM FOTO fuer die Foto-Metrik (SPEC_STOERMASKE.md, Nutzerfreigabe 11.11.).

Zweck: Fotokanten von Dingen, die ein Gebaeudemodell nie hat (Menschen, Fahrzeuge, Schilder, Tische/Stuehle/Schirme/Staende/Zelte/Markisen,
Pflanzen/Kuebel, Fahnen), senken den Recall dauerhaft. Diese Pixel sollen in teil_fotoform (--stoermaske an) nicht zaehlen.
NICHT maskiert: Gebaeudeteile, Lampen/Masten, Himmel, Figuren/Statuen am Gebaeude (Modellteile!) - 'person' nur mit Bodenkontakt
(handy_masken_v2: Statuen haben unter sich Fassade/Balkon, nie Boden), siehe dort (b).

WIEDERVERWENDET aus tools/handy_masken_v2.py (nichts neu gebaut): SegFormer-ADE20K (seg_analyse, namen, ids_von), Komponentenlogik inkl.
Bodenkontakt-Test (komponenten), OWLv2-Boxen fuer Plane/Zelt/Schirm (owl_laden, owl_boxen, owl_flaechen), Maskenschreiben (nachbearbeiten).
Neu hier nur: die Klassenliste, das Entzerren des Fotos wie foto_diff (die Kostenkarte liegt im k1-entzerrten Bild), der Randpuffer aus der Kamera
(Schwelle 0,14 m im Bild) und Cache/Bericht/Blickbilder.

Ausgabe: <ausgabe>/<objekt>/<foto>.png (255 = benutzen, 0 = ignorieren; Rahmen = entzerrtes Foto in Volllaufloesung),
         <ausgabe>/<objekt>/bericht.json (Klassen, Flaechenanteil je Foto), <ausgabe>/<objekt>/blick/<foto>.jpg (Maske rot ueber dem Foto).
  /media/oem/scan/venv-seg/bin/python -W ignore -I tools/foto_stoermaske.py <objekt> [--fotos a,b] [--alle] [--kein_blick]
Lizenz: wie handy_masken_v2 (SegFormer s. modelle/LIZENZ_WERKZEUGE.md, OWLv2 Apache-2.0)."""
import sys, os, json, glob, argparse, time, threading
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import handy_masken_v2 as H
import pfade as P_
if os.path.isdir("/media/oem/scan/hf_cache"): os.environ.setdefault("HF_HOME", "/media/oem/scan/hf_cache")   # 29.11.2026: Gewichte (SegFormer-B4, OWLv2) liegen dort, nicht in ~/.cache (Kettenstufe lief offline rc 1)

R0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = __import__("pfade").cache_ordner("stoermaske")
# Klassen (ADE20K-Namen aus id2label). Gebaeude/Himmel/Lampen/Masten/Skulpturen/Saeulen stehen bewusst NICHT hier.
STOERER_ZUSATZ = ("signboard", "poster", "trade name", "bulletin board",                     # Schilder / Plakate / Ladenschilder
                  "table", "chair", "armchair", "swivel chair", "stool", "bench", "awning",   # Tische, Stuehle, Markise
                  "tree", "plant", "flower", "pot", "palm", "basket", "barrel", "ashcan",     # Pflanzen, Kuebel, Tonnen
                  "flag", "bag")                                                              # Fahnen, Taschen
# Pflanzen/Kuebel/Taschen NUR mit Bodenkontakt (Sichtprobe 11.11.: ohne Test maskierte 'plant/flower' Erker-Wappen und Rippenflecken im Gewoelbe = Gebaeude);
# OWL-Boxen > 25 % Bild verworfen (Schirm-Box ueber dem ganzen Gewoelbe d17 = 47,7 % Fehlmaske).
H.BODENPFLICHT = tuple(H.BODENPFLICHT) + ("plant", "flower", "pot", "palm", "tree", "bag", "barrel", "basket", "ashcan")
H.P["owl_max"] = 0.25
SCHILD, SCHILD_MIN = ("signboard", "poster", "trade name", "bulletin board"), 0.002
WAND_RING, WAND_FLAECHE = 0.6, 0.004   # kleine 'Person/Pflanze' mit ringsum Wand/Gewoelbe = Schlussstein/Wappen (Sichtprobe d17, 6182, 6206, 6124)
# 29.11.2026 BEWUCHS VOR HIMMEL (Pod-Messung: kahles Geaest eigen 153459/153501, commons 192, ov_0038 'kein Bodenkontakt' -> unmaskiert, F1 unveraendert):
# Fehlerklasse "Bewuchs ohne sichtbaren Stamm/Boden faellt durch die Schutzregel". Die Bodenpflicht (Schutz fuer Wappen/Wandbilder) bleibt; ZWEITES, unabhaengiges
# Merkmal, das ein Wandbild/Wappen nie hat: der Ring um die Bewuchs-Komponente enthaelt HIMMEL (ein gemalter Baum/Wappen liegt ganz in der Wand, Ring = Fassade).
BEWUCHS = ("tree", "plant", "palm", "flower")
BEWUCHS_HIMMEL = 0.1   # Register tools/schwellen_register.json (Herleitung dort: gemessene Ringanteile Himmel Baum vs. Bauschmuck, 71 Schwabentor-Fotos)


def ring_himmel(seg, nm, cls_ids, comp):
    """Anteil HIMMEL im Ring um die Komponente (nur Pixel, die keine Stoerer-Klasse sind; Ring wie handy_masken_v2.kontext: Radius 0,25 x Wurzel(Flaeche))."""
    dyn = np.isin(seg, list(cls_ids["alle"])); sky = np.zeros(256, bool); sky[H.ids_von(nm, H.HIMMEL)] = True
    r = max(3, int(round(0.25 * np.sqrt(comp.sum()))))
    ring = (cv2.dilate(comp, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0) & (comp == 0) & ~dyn
    return float(sky[seg][ring].mean()) if ring.any() else 0.0


_komp0 = H.komponenten
def _komponenten(seg, nm, cls_ids):
    res = _komp0(seg, nm, cls_ids)
    for rec, comp in res:
        if rec["klasse"] in BEWUCHS:
            rec["ring_himmel"] = round(ring_himmel(seg, nm, cls_ids, comp), 3)
            if not rec["behalten"] and rec["grund"].startswith("kein Bodenkontakt") and rec["ring_himmel"] >= BEWUCHS_HIMMEL:
                rec.update(behalten=True, grund="Bewuchs vor Himmel (Ring %.0f %% Himmel, kein Wandbild)" % (100 * rec["ring_himmel"]))
                continue   # kein 'kleiner Fleck ringsum Fassade' - der Ring ist nicht nur Fassade
        if rec["behalten"] and "ring_fassade" in rec and rec["flaeche"] < WAND_FLAECHE and rec["ring_fassade"] >= WAND_RING:
            rec.update(behalten=False, grund="kleiner Fleck ringsum Fassade/Gewoelbe (Bauschmuck)")
        if rec["behalten"] and rec["klasse"] in SCHILD and rec["flaeche"] < SCHILD_MIN:   # Schlusssteine/Wappen werden als winziges 'signboard' erkannt (d17, 6182, 6124)
            rec.update(behalten=False, grund="Schild < %.1f %% Bild (Bauschmuck-Verdacht)" % (100 * SCHILD_MIN))
    return res
H.komponenten = _komponenten
PUFFER_M = 0.14        # = teil_fotoform --schwelle 0,4 x Kappe 0,35 m: Saum, in dem eine Modellkante noch als 'getroffen' gilt
PUFFER_MIN, PUFFER_MAX = 2, 40
ROH = "roh"            # Unterordner der Rohmasken (Rahmen Originalfoto) der Kettenstufe 'stoermaske'


def klassen(nm):
    """Klassen-Id-Liste: Bewegtes/Bodenpflichtiges/Stand aus handy_masken_v2 plus Zusatzliste (alles aus id2label, keine Festnummern)."""
    return sorted(H.ids_von(nm, H.IMMER + H.BODENPFLICHT + H.MARKT + STOERER_ZUSATZ))


def foto_laden(obj, objp, nr):
    """(Bild entzerrt wie foto_diff, K, Pfad) oder None. Gleiche Quelle wie teil_fotoform/foto_diff: fotos_dir/<nr>_*, K-Datei des Objekts."""
    import fehlteile_finden as FF
    kp = FF.k_datei(objp, obj, R0, nr)
    if not kp or not os.path.exists(kp): return None
    K = json.load(open(kp)); bild = foto_datei(obj, nr, K.get("kamera"))
    if not bild or "kamera" not in K: return None
    im = cv2.imread(bild[0])
    if im is None: return None
    im, _k1 = FF.foto_entzerren(im, K.get("kamera", {}))
    return im, K, bild[0]


def quelle_da(obj, objp, nr):
    """K-Datei mit Kamera UND Bilddatei vorhanden (ohne das Bild zu lesen)."""
    import fehlteile_finden as FF
    kp = FF.k_datei(objp, obj, R0, nr)
    if not kp or not os.path.exists(kp): return False
    K = json.load(open(kp)); return "kamera" in K and bool(foto_datei(obj, nr, K.get("kamera")))


def foto_datei(obj, nr, kamera):
    """Bilddatei wie teil_fotoform: genau <nr>.<ext> (Kettenfotos), sonst <nr>_* (Kaufhaus), sonst K.bild_datei (Zusatzfotos, 28.11.).
    29.11.2026 (Pod-Lauf: nur <nr>_* gesucht -> 71x 'kein Foto'). -> [pfad] oder []."""
    import pfade
    fd = os.path.join(R0, obj["fotos_dir"])
    return glob.glob(os.path.join(fd, glob.escape(nr) + ".*")) or glob.glob(os.path.join(fd, glob.escape(nr) + "_*")) or pfade.foto_aus_k(kamera)


def puffer_px(obj, objp, K, nr, W, H_, modell_zentrum):
    """Randpuffer in Pixeln: PUFFER_M am Modell (Abstand Kamera - Modellmitte, Rahmen wie teil_fotoform.rahmen)."""
    import fehlteile_finden as FF
    R, t, f, _, _ = FF.kamera_laden(K, obj, nr, R0, W, H_)
    cam = -np.asarray(R).T @ np.asarray(t, float).reshape(3)
    d = float(np.linalg.norm(np.asarray(modell_zentrum, float) - cam))
    return int(np.clip(round(PUFFER_M * float(f) / max(d, 1.0)), PUFFER_MIN, PUFFER_MAX)), d


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--fotos"); ap.add_argument("--alle", action="store_true")
    ap.add_argument("--ausgabe", default=CACHE); ap.add_argument("--stl"); ap.add_argument("--breite", type=int, default=1536)
    ap.add_argument("--owl_score", type=float, default=H.P["owl_score"]); ap.add_argument("--kein_owl", action="store_true")
    ap.add_argument("--kein_blick", action="store_true"); ap.add_argument("--blick_fotos", help="Blickbilder nur fuer diese Fotos (Komma), sonst alle")
    ap.add_argument("--neu", action="store_true", help="vorhandene Masken neu rechnen")
    ap.add_argument("--roh", action="store_true", help="Kettenstufe: Rohmasken (Originalfoto-Rahmen) fuer alle Fotos von --ausrichtung im Ordner --bilder (braucht keine K-Dateien)")
    ap.add_argument("--ausrichtung"); ap.add_argument("--bilder"); ap.add_argument("--nur_liste", action="store_true", help="mit --roh: nur zaehlen/auflisten, nichts rechnen (Probelauf)")
    a = ap.parse_args(argv); H.P["owl_score"] = a.owl_score
    a.objekt = os.path.basename(os.path.dirname(os.path.abspath(a.objekt))) if a.objekt.endswith(".json") else a.objekt
    if a.roh:
        if not (a.ausrichtung and a.bilder): ap.error("--roh braucht --ausrichtung und --bilder")
        return roh_main(a)
    objp = os.path.join(R0, "modelle", a.objekt, "objekt.json"); obj = json.load(open(objp))
    fotos = a.fotos.split(",") if a.fotos else sorted(os.path.basename(p)[2:-5] for p in glob.glob(os.path.join(os.path.dirname(objp), "messprotokoll", "K-*.json")))
    od = os.path.join(a.ausgabe, a.objekt); bd = os.path.join(od, "blick"); os.makedirs(bd, exist_ok=True)
    bp = os.path.join(od, "bericht.json"); bericht = json.load(open(bp)) if os.path.exists(bp) else {"fotos": {}}
    todo = [nr for nr in fotos if a.neu or not os.path.exists(os.path.join(od, nr + ".png"))]
    print(f"{len(fotos)} Fotos, {len(todo)} zu rechnen", flush=True)
    if not fotos: print("FEHLER: 0 Fotos (keine K-Dateien/--fotos leer) - keine Maske gerechnet", flush=True); return 2
    ohne = [nr for nr in todo if not quelle_da(obj, objp, nr)]   # vor dem Modell-Laden: Fotos ohne Bild/Kamera (29.11.: 71x 'kein Foto' lief leer gruen)
    if ohne: print(f"WARNUNG: {len(ohne)} von {len(todo)} Fotos ohne Bilddatei/K-Kamera (z. B. {', '.join(ohne[:3])})", flush=True)
    todo = [nr for nr in todo if nr not in set(ohne)]
    # Modellmitte (Kamerarahmen) fuer den Pixelpuffer
    import trimesh, teil_fotoform as TFF
    stl = a.stl or os.path.join(R0, obj["stl"]); m = trimesh.load(stl, force="mesh"); m.apply_scale(obj.get("stl_massstab", 87) / 1000.0)
    import fehlteile_finden as FF
    zentrum_roh = m.bounds.mean(0)
    if todo:
        import torch
        from transformers import SegformerForSemanticSegmentation
        dev = "cuda" if torch.cuda.is_available() else "cpu"; fp16 = dev == "cuda"
        model = SegformerForSemanticSegmentation.from_pretrained(H.MODELL).eval().to(dev)
        if fp16: model = model.half()
        nm = H.namen(model.config.id2label); cls_ids = dict(alle=klassen(nm))
        print("Klassen:", {c: nm[c] for c in cls_ids["alle"]}, flush=True)
        owl = None if a.kein_owl else H.owl_laden(dev)
        mean = np.array([0.485, 0.456, 0.406], np.float32); std = np.array([0.229, 0.224, 0.225], np.float32)
        t0 = time.time()
        for i, nr in enumerate(todo):
            r = foto_laden(obj, objp, nr)
            if r is None: print(f"  {nr}: kein Foto/keine Kamera", flush=True); ohne.append(nr); continue
            im, K, pfad = r; Hh, Ww = im.shape[:2]
            tr = TFF.rahmen(stl, obj, K["kamera"]); pu, dist = puffer_px(obj, objp, K, nr, Ww, Hh, zentrum_roh + tr)
            try:
                seg = H.seg_analyse(model, [im], a.breite, dev, fp16, mean, std, H.ANALYSE_B)[0]
                bx = H.owl_boxen(owl, [im], dev, a.owl_score)[0] if owl else []
            except torch.cuda.OutOfMemoryError:
                torch.cuda.empty_cache(); print(f"  {nr}: OOM", flush=True); raise
            torch.cuda.empty_cache()
            pa = os.path.join(od, nr + ".png")
            _, anteil, recs = H.nachbearbeiten((pa, seg, (Hh, Ww), bx, nm, cls_ids, pu))
            kl = {}
            for rc in recs:
                if rc["behalten"]: kl[rc["klasse"]] = kl.get(rc["klasse"], 0) + 1
            bericht["fotos"][nr] = dict(maskiert_anteil=anteil, puffer_px=pu, abstand_m=round(dist, 1), bild=[Ww, Hh], klassen=kl,
                                        komponenten=[{k: v for k, v in rc.items()} for rc in recs])
            P_.json_wenn_anders(bp, bericht)
            print(f"  {nr}: maskiert {100 * anteil:.1f} % Puffer {pu} px Klassen {kl} ({time.time() - t0:.0f} s)", flush=True)
        if dev == "cuda": print(f"GPU-Spitze {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB", flush=True)
    bericht.update(version="v1", segformer=H.MODELL, owl=None if a.kein_owl else H.OWL, abfragen=H.OWL_ABFRAGEN, zusatzklassen=list(STOERER_ZUSATZ), puffer_m=PUFFER_M)
    P_.json_wenn_anders(bp, bericht)   # 01.12.2026: nur bei Inhaltsaenderung (sonst mtime neu -> Fingerabdruck eingefrorener Staende offen)
    vorhanden = sum(os.path.exists(os.path.join(od, nr + ".png")) for nr in fotos)
    print(f"STOERMASKE: Masken vorhanden {vorhanden} von {len(fotos)}" + (f", OHNE Foto/Kamera {len(ohne)} (z. B. {', '.join(ohne[:3])})" if ohne else ""), flush=True)
    bericht["rc"] = 0 if vorhanden == len(fotos) else (2 if vorhanden == 0 else 3)
    if not a.kein_blick:
        bf = set(a.blick_fotos.split(",")) if a.blick_fotos else None
        for nr in fotos:
            if bf is not None and nr not in bf: continue
            pa = os.path.join(od, nr + ".png")
            if not os.path.exists(pa): continue
            r = foto_laden(obj, objp, nr)
            if r is None: continue
            im = r[0]; mk = cv2.imread(pa, 0) == 0
            ov = im.copy(); ov[mk] = (0.45 * ov[mk] + 0.55 * np.array((0, 0, 255))).astype(np.uint8)
            cs, _ = cv2.findContours(mk.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(ov, cs, -1, (0, 255, 255), 2)
            s = 1500.0 / ov.shape[1]; ov = cv2.resize(ov, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            cv2.putText(ov, f"{nr} maskiert {100 * mk.mean():.1f}%", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 3)
            cv2.imwrite(os.path.join(bd, nr + ".jpg"), ov, [cv2.IMWRITE_JPEG_QUALITY, 85])
    return bericht["rc"]   # 29.11.2026: 0 alle Masken da, 3 teilweise, 2 keine (vorher immer 0 = leer gruen)


_MC = dict(d={}, bytes=0, treffer=0, fehl=0, raus=0); _MC_LOCK = threading.Lock()                     # Maskencache 05.12.2026 (LZ1: bauplan_loch_gewaende rief maske_laden 1350 x, 21 von 36 s imread auf immer dieselben Dateien)


class PackMaske:
    """Bool-Maske (H, W) bitweise gepackt (1/8 des Speichers); `m[yi, xi]` (Index-Felder) liest Pixel ohne die ganze Maske zu entpacken, np.asarray(m) / m.voll() = volle bool-Maske."""
    __slots__ = ("pk", "shape")
    def __init__(self, m): self.shape = m.shape; self.pk = np.packbits(m, axis=1)
    def __getitem__(self, ix):
        yi, xi = ix; xi = np.asarray(xi); return ((self.pk[yi, xi >> 3] >> (7 - (xi & 7))) & 1).astype(bool)
    def voll(self): return np.unpackbits(self.pk, axis=1, count=self.shape[1]).view(bool)
    def __array__(self, dtype=None, copy=None): v = self.voll(); return v if dtype is None else v.astype(dtype)
    @property
    def nbytes(self): return self.pk.nbytes


def maske_gepackt(objekt, nr, W, H_, ausgabe=CACHE, kk=None):
    """wie maske_laden (gleiche Pixel), aber als PackMaske und mit Cache im Speicher (Schluessel: Datei + Aenderungszeit + Groesse + Kamera-k1; LRU, Obergrenze
    RCPARK_MASKEN_CACHE_MB, Standard 400 MiB; 0 = kein Cache). None, wenn keine Maske existiert."""
    p = os.path.join(ausgabe, objekt, nr + ".png"); roh = False
    if not os.path.exists(p):
        p = os.path.join(ausgabe, objekt, ROH, nr + ".png"); roh = True
        if not os.path.exists(p): return None
    try: st = os.stat(p); sig = (p, st.st_mtime_ns, st.st_size, W, H_, bool(roh and kk), json.dumps({k_: kk.get(k_) for k_ in ("k1", "f_px", "cx", "cy")}, sort_keys=True, default=str) if (roh and kk) else "")
    except OSError: return None
    lim = float(os.environ.get("RCPARK_MASKEN_CACHE_MB", "400") or 0) * 2 ** 20
    with _MC_LOCK:
        g = _MC["d"].pop(sig, None)
        if g is not None: _MC["d"][sig] = g; _MC["treffer"] += 1; return g                   # LRU: ans Ende
    m = cv2.imread(p, 0)
    if m is None: return None
    if m.shape != (H_, W): m = cv2.resize(m, (W, H_), interpolation=cv2.INTER_NEAREST)
    if roh and kk:
        import stoer_sicht as SS
        b = SS.maske_entzerren(m == 0, kk)
    else: b = m == 0
    g = PackMaske(np.ascontiguousarray(b)); _MC["fehl"] += 1
    if lim > 0:
        with _MC_LOCK:
            if sig in _MC["d"]: _MC["bytes"] -= _MC["d"].pop(sig).nbytes                    # zwei Faeden lasen gleichzeitig: nicht doppelt zaehlen
            _MC["d"][sig] = g; _MC["bytes"] += g.nbytes
            while _MC["bytes"] > lim and len(_MC["d"]) > 1:
                k_ = next(iter(_MC["d"])); _MC["bytes"] -= _MC["d"].pop(k_).nbytes; _MC["raus"] += 1
    return g


def maske_laden(objekt, nr, W, H_, ausgabe=CACHE, kk=None):
    """Von teil_fotoform genutzt: bool-Feld (H,W) im ENTZERRTEN Rahmen, True = Stoerer (ignorieren); None, wenn keine Maske fuer das Foto existiert.
    29.11.2026: fehlt die entzerrte Maske, aber die Kettenstufe 'stoermaske' hat eine Rohmaske (<ausgabe>/<objekt>/roh/<nr>.png, Rahmen Originalfoto)
    geschrieben, wird diese mit der Kamera kk (k1) entzerrt (stoer_sicht.maske_entzerren).
    05.12.2026 (LZ1): ueber maske_gepackt mit Speichercache - dieselbe Datei wird nur einmal gelesen/entzerrt (Ergebnis bitgleich zum Lesen von Hand)."""
    g = maske_gepackt(objekt, nr, W, H_, ausgabe, kk)
    return None if g is None else g.voll()


def roh_main(a):
    """KETTENSTUFE 'stoermaske' (29.11.2026, gesamtkette.py VOR der Kantenstufe): Rohmasken (Rahmen = Originalfoto, NICHT entzerrt) fuer alle Fotos der
    Ausrichtung, die im Bildordner liegen -> <ausgabe>/<objekt>/roh/<foto ohne Endung>.png (255 = benutzen) + roh/bericht.json. Kameras brauchen
    keine K-Dateien (die schreibt erst die Stufe fototor): Puffer PUFFER_M aus Brennweite + Abstand Kamera - Modellmitte der Ausrichtung (kantenstufe.kameras).
    Vorhandene Masken bleiben (Cache, --neu = alle neu). rc 0 = alle Fotos haben eine Maske, 3 = mindestens ein Foto ohne Maske (Zahl in der Zeile)."""
    import kantenstufe as KS
    A = json.load(open(a.ausrichtung)); K = KS.kameras(A, a.bilder)
    od = os.path.join(a.ausgabe, a.objekt, ROH); os.makedirs(od, exist_ok=True); bp = os.path.join(od, "bericht.json")
    bericht = json.load(open(bp)) if os.path.exists(bp) else {"fotos": {}}
    fotos = sorted(K)
    todo = [f for f in fotos if a.neu or not os.path.exists(os.path.join(od, os.path.splitext(f)[0] + ".png"))]
    print(f"STOERMASKE roh: {len(fotos)} Fotos der Ausrichtung im Bildordner, {len(todo)} zu rechnen ({od})", flush=True)
    if a.nur_liste:
        print("\n".join(todo[:20])); return 0
    mitte = np.zeros(3)
    try:
        import trimesh
        objp = os.path.join(R0, "modelle", a.objekt, "objekt.json"); obj = json.load(open(objp))
        mm = trimesh.load(a.stl or os.path.join(R0, obj["stl"]), force="mesh"); mm.apply_scale(obj.get("stl_massstab", 87) / 1000.0); mitte = mm.bounds.mean(0)   # Modellrahmen = STL-Meter (kantenstufe)
    except Exception as e: print(f"WARNUNG: keine Modellmitte ({type(e).__name__}) - Puffer aus dem Mittel der Kameraabstaende zum Ursprung", flush=True)
    if todo:
        import torch
        from transformers import SegformerForSemanticSegmentation
        dev = "cuda" if torch.cuda.is_available() else "cpu"; fp16 = dev == "cuda"
        model = SegformerForSemanticSegmentation.from_pretrained(H.MODELL).eval().to(dev)
        if fp16: model = model.half()
        nm = H.namen(model.config.id2label); cls_ids = dict(alle=klassen(nm)); owl = None if a.kein_owl else H.owl_laden(dev)
        mean = np.array([0.485, 0.456, 0.406], np.float32); std = np.array([0.229, 0.224, 0.225], np.float32); t0 = time.time()
        for f in todo:
            im = cv2.imread(os.path.join(a.bilder, f), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
            if im is None: print(f"  {f}: Bild nicht lesbar", flush=True); continue
            Hh, Ww = im.shape[:2]; k = K[f]; s_ = Ww / max(float(k["W"]), 1.0)
            d = float(np.linalg.norm(np.asarray(k["C"], float) - mitte))
            pu = int(np.clip(round(PUFFER_M * float(k["f"]) * s_ / max(d, 1.0)), PUFFER_MIN, PUFFER_MAX))
            seg = H.seg_analyse(model, [im], a.breite, dev, fp16, mean, std, H.ANALYSE_B)[0]
            bx = H.owl_boxen(owl, [im], dev, a.owl_score)[0] if owl else []
            if dev == "cuda": torch.cuda.empty_cache()
            _, anteil, recs = H.nachbearbeiten((os.path.join(od, os.path.splitext(f)[0] + ".png"), seg, (Hh, Ww), bx, nm, cls_ids, pu))
            kl = {}
            for rc in recs:
                if rc["behalten"]: kl[rc["klasse"]] = kl.get(rc["klasse"], 0) + 1
            bericht["fotos"][f] = dict(maskiert_anteil=anteil, puffer_px=pu, abstand_m=round(d, 1), bild=[Ww, Hh], klassen=kl)
            P_.json_wenn_anders(bp, bericht)
            print(f"  {f}: maskiert {100 * anteil:.1f} % Puffer {pu} px Klassen {kl} ({time.time() - t0:.0f} s)", flush=True)
    bericht.update(version="v1_roh", rahmen="originalfoto (nicht entzerrt)", segformer=H.MODELL, owl=None if a.kein_owl else H.OWL, zusatzklassen=list(STOERER_ZUSATZ), puffer_m=PUFFER_M)
    P_.json_wenn_anders(bp, bericht)   # 01.12.2026: nur bei Inhaltsaenderung (sonst mtime neu -> Fingerabdruck eingefrorener Staende offen)
    fehlt = [f for f in fotos if not os.path.exists(os.path.join(od, os.path.splitext(f)[0] + ".png"))]
    print(f"STOERMASKE roh: {len(fotos) - len(fehlt)} von {len(fotos)} Fotos mit Maske, {len(fehlt)} OHNE Maske" + (f" (z. B. {', '.join(fehlt[:5])})" if fehlt else ""), flush=True)
    return 3 if fehlt else 0


if __name__ == "__main__":
    r_ = main()
    sys.exit(r_ if isinstance(r_, int) else 0)
