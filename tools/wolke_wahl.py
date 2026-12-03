#!/usr/bin/env python3
"""wolke_wahl.py - EINE Stelle: welche Fotowolke darf als VERDECKUNGS-Veto fuer ein Objekt gelten (Nutzerentscheid 03.12.2026 "nur objekteigene Wolke").

Warum: teil_fotoform, flaechen_mass, foto_lokal, wolke_verdeckung_karte und die Pod-Dateiliste nahmen bei fehlendem objekt.json kreis.wolke still eine
FESTE Kaufhaus-Wolke (/media/oem/scan/rc-park_null/wolke_gemeinsam/lot2/j_voll_lot2.npy, 08.11.). Sie wirkte bei jedem Objekt, dessen K-Dateien
'rahmen_verschiebung' tragen: Schwabentor = fremder Klotz in der Gasse vor dem Tor (Dreiervergleich v3_a 210 von 723 Teil-Foto-Paaren
'wolke-verdeckt'), kaufhaus_gk2 = Wolke ~1 m versetzt. Klasse: Verdeckungs-Veto aus einer Wolke ohne Pruefung, ob sie zum Objekt gehoert und dort sitzt.

Regel (generisch, kein Sonderfall je Objekt):
  1. HERKUNFT: nur Wolken, die das Objekt selbst nennt - --wolke (Aufrufer), objekt.json kreis.wolke, modelle/<obj>/wolken.json-Quelle mit
     rahmen "modell" (.npy). KEIN globaler Standard mehr.
  2. LAGE: Wolke (Kamerarahmen) gegen die Modellflaeche (STL x Massstab + rahmen_verschiebung der K-Dateien):
       median_d   = Median-Abstand der Wolkenpunkte im Modellkasten (+ LAGE_RAND_M) zur Modellflaeche  <= LAGE_MEDIAN_M
       abdeckung  = Anteil der Modellflaechen-Stichprobe mit Wolkenpunkt naeher als LAGE_D_M              >= LAGE_ABDECKUNG_MIN
       n_nahe     = Wolkenpunkte im Modellkasten                                                         >= LAGE_MIN_PUNKTE
     Schwellen + Herleitung: tools/schwellen_register.json (Messung 03.12.: eigene Wolke schwabentor-1122 median 0,10 m / Abdeckung 0,74;
     lot2 gegen schwabentor/schwab_v3/schwabentor-1122/kaufhaus_gk/kaufhaus_gk2 median 0,80-2,31 m / Abdeckung 0,031-0,062).
  3. Sonst Verdeckung AUS mit sichtbarem HINWEIS (Rueckgabe 'grund', Aufrufer druckt ihn und schreibt ihn in die Ausgabe-JSON) - nie still.
Nur Lage-Veto, NIE Gestalt (OBERSTE REGEL): die Wolke entscheidet hier nur, ob ein Teilpixel verdeckt ist.

kandidaten() kommt ohne numpy/trimesh aus (Pod-Dateiliste laeuft mit nacktem python3); waehlen() braucht numpy + trimesh + scipy (venv-seg / rcpark).
Ergebnis der Lagepruefung wird je (Wolke, STL, Massstab, Rahmen) zwischengespeichert (pfade.cache_ordner("wolke_lage")) - Kindprozesse rechnen nicht neu.
Verwandt: tools/wolke_verdeckung.py (Verdecker, Z-Puffer der Wolke), tools/teil_fotoform.py (verdecker_waehlen), tools/abweichungsfinder.py (Fremdverdecker
aus wolken.json), tools/wolke_vereinigen.py (Register wolken.json), tools/pod_mess/dateiliste.py (Upload der Wolke).
Aufruf (Diagnose): tools/py tools/wolke_wahl.py <objekt> [--stl S] [--wolke W]   -> druckt Wahl + Lagezahlen.
Test: tools/test_wolke_wahl.py
"""
import os, sys, json, hashlib

LAGE_MEDIAN_M = 0.3        # B  Register tools/schwellen_register.json
LAGE_D_M = 0.3             # B  Abstand "Wolkenpunkt auf der Modellflaeche"
LAGE_ABDECKUNG_MIN = 0.2   # B
LAGE_RAND_M = 2.0          # B  Rand um den Modellkasten fuer "Wolkenpunkte am Objekt"
LAGE_MIN_PUNKTE = 1000     # B
STICHPROBE = 300000        # A  Rechenaufwand (Modellflaeche / Wolke), Zahlen stabil auf 0,01 (Prototyp 03.12.)
VERSION = "lage_v1"        # Cache-Schluessel: bei Aenderung der Pruefung hochzaehlen
ALT_STANDARD = "/media/oem/scan/rc-park_null/wolke_gemeinsam/lot2/j_voll_lot2.npy"   # nur fuer Hinweise/Tests (frueherer stiller Standard)


def _abs(p, root):
    return p if os.path.isabs(p) else os.path.join(root, p)


def objekt_orte(obj, objp, root):
    """Objektordner in Suchreihenfolge wie fehlteile_finden.k_datei: der Ordner von objekt.json, dann der Ordner der Masstabelle (Original-Objektordner,
    wenn objekt.json ein Spiegel ist - dreiervergleich _dv_<obj>_<pid> traegt nur objekt.json). -> [(ordner, repo-wurzel des ordners)]"""
    o = [os.path.dirname(os.path.abspath(objp))]
    if isinstance(obj.get("masstabelle"), str): o.append(os.path.dirname(os.path.abspath(_abs(obj["masstabelle"], root))))
    aus = []
    for d in o:
        if d not in [x for x, _ in aus]: aus.append((d, os.path.dirname(os.path.dirname(d))))
    return aus


def kandidaten(obj, objp, root, explizit=None):
    """[(pfad, herkunft)] in Vorrang-Reihenfolge, nur objekteigene Quellen. Ohne numpy (Pod-Dateiliste).
    Relative Pfade: kreis.wolke gegen root (sonst gegen die Wurzel des Original-Objekts), wolken.json gegen die Wurzel ihres Objektordners."""
    if explizit: return [(_abs(explizit, root), "--wolke")]
    k = []; orte = objekt_orte(obj, objp, root)
    w = (obj.get("kreis") or {}).get("wolke")
    if w:
        p = _abs(w, root)
        if not os.path.exists(p): p = next((_abs(w, r) for _, r in orte if os.path.exists(_abs(w, r))), p)
        k.append((p, "objekt.json kreis.wolke"))
    for d, r in orte:
        try: Q = json.load(open(os.path.join(d, "wolken.json"))).get("quellen") or []
        except (OSError, ValueError): continue
        for q in Q:
            if q.get("rahmen") == "modell" and str(q.get("pfad", "")).endswith(".npy"): k.append((_abs(q["pfad"], r), f"wolken.json:{q.get('name', '?')}"))
        break                                                                         # erstes Register gilt (Spiegel vor Original)
    return k


def lage(P, mesh, seed=0):
    """Lagezahlen einer Wolke P (N x >=3, Kamerarahmen) gegen ein trimesh im selben Rahmen. -> dict (median_d, abdeckung, n_nahe, ...)."""
    import numpy as np, trimesh
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed)
    step = max(1, len(P) // (10 * STICHPROBE))                                     # 16 Mio. Punkte: jeder 5. (Kasten-Filter auf ~3 Mio.)
    Pa = np.asarray(P[::step, :3], np.float32)
    lo, hi = mesh.bounds[0] - LAGE_RAND_M, mesh.bounds[1] + LAGE_RAND_M
    Pn = Pa[np.all((Pa >= lo) & (Pa <= hi), axis=1)]
    n_nahe = int(len(Pn)) * step
    if len(Pn) > STICHPROBE: Pn = Pn[rng.choice(len(Pn), STICHPROBE, replace=False)]
    out = dict(n_wolke=int(len(P)), n_nahe=n_nahe, median_d=None, auf_flaeche=0.0, abdeckung=0.0)
    if len(Pn) == 0: return out
    S, _ = trimesh.sample.sample_surface(mesh, STICHPROBE, seed=seed)
    d, _ = cKDTree(S).query(Pn, k=1, workers=4)
    dS, _ = cKDTree(Pn).query(S, k=1, workers=4)
    out.update(median_d=round(float(np.median(d)), 3), auf_flaeche=round(float((d <= LAGE_D_M).mean()), 3), abdeckung=round(float((dS <= LAGE_D_M).mean()), 3))
    return out


def urteil(L):
    """Lagezahlen -> (ok, grund)."""
    if L.get("n_nahe", 0) < LAGE_MIN_PUNKTE: return False, f"nur {L.get('n_nahe', 0)} Wolkenpunkte am Modell (< {LAGE_MIN_PUNKTE})"
    if L["median_d"] is None or L["median_d"] > LAGE_MEDIAN_M: return False, f"Wolke sitzt nicht am Modell: Median-Abstand {L['median_d']} m > {LAGE_MEDIAN_M} m"
    if L["abdeckung"] < LAGE_ABDECKUNG_MIN: return False, f"Wolke deckt das Modell nicht: Abdeckung {L['abdeckung']} < {LAGE_ABDECKUNG_MIN}"
    return True, f"Lage ok (Median {L['median_d']} m, Abdeckung {L['abdeckung']})"


def _cache_pfad(wp, stl, sc, tr):
    try:
        import pfade; d = pfade.cache_ordner("wolke_lage")          # RCPARK_CACHE_WURZEL (Probelauf/Test) oder /media/oem/scan/rc-park_tmp
    except Exception: import tempfile; d = os.path.join(tempfile.gettempdir(), "wolke_lage")
    sw, ss = os.stat(wp), os.stat(stl)
    k = json.dumps([VERSION, os.path.abspath(wp), sw.st_size, sw.st_mtime_ns, os.path.abspath(stl), ss.st_size, ss.st_mtime_ns, round(float(sc), 6),
                    [round(float(x), 4) for x in tr], LAGE_RAND_M, LAGE_D_M, STICHPROBE])
    return os.path.join(d, hashlib.sha1(k.encode()).hexdigest()[:20] + ".json")


def lage_pruefen(wp, stl, sc, tr, mesh=None):
    """Lagezahlen (mit Cache). mesh optional schon geladen (unskaliert, wie STL-Datei)."""
    cp = _cache_pfad(wp, stl, sc, tr)
    try: return json.load(open(cp))
    except (OSError, ValueError): pass
    import numpy as np, trimesh
    m = (mesh.copy() if mesh is not None else trimesh.load(stl, force="mesh")); m.apply_scale(sc); m.apply_translation(np.asarray(tr, float))
    L = lage(np.load(wp, mmap_mode="r"), m)
    try:
        os.makedirs(os.path.dirname(cp), exist_ok=True); tmp = f"{cp}.{os.getpid()}"; json.dump(L, open(tmp, "w")); os.replace(tmp, cp)
    except OSError: pass
    return L


def rahmen_der_kameras(objp, fotos=None, obj=None, root=None):
    """Haeufigste rahmen_verschiebung der K-Dateien (Fotos 'fotos' oder alle; Suche wie k_datei: Objektordner, dann Masstabellen-Ordner)
    -> (tr|None, n_mit, n_ohne)."""
    import glob, collections
    if obj is None: obj = json.load(open(objp))
    kds = [os.path.join(d, "messprotokoll") for d, _ in objekt_orte(obj, objp, root or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(objp)))))]
    if fotos: ps = [next((os.path.join(kd, f"K-{f}.json") for kd in kds if os.path.exists(os.path.join(kd, f"K-{f}.json"))), "") for f in fotos]
    else: ps = sorted(next((g for g in (glob.glob(os.path.join(kd, "K-*.json")) for kd in kds) if g), []))
    c = collections.Counter(); ohne = 0
    for p in ps:
        try: kk = json.load(open(p)).get("kamera") or {}
        except (OSError, ValueError): continue
        if "rahmen_verschiebung" in kk: c[tuple(round(float(x), 4) for x in kk["rahmen_verschiebung"])] += 1
        else: ohne += 1
    if not c: return None, 0, ohne
    tr, n = c.most_common(1)[0]
    return list(tr), sum(c.values()), ohne


def waehlen(obj, objp, root, stl, tr, explizit=None, mesh=None):
    """Objekteigene, am Modell sitzende Verdeckungswolke. -> dict(pfad=<npy>|None, herkunft, grund, lage, rahmen).
    pfad None = Verdeckung AUS; 'grund' ist dann der Hinweis, den der Aufrufer sichtbar druckt."""
    sc = obj.get("stl_massstab", 87) / 1000.0
    K = kandidaten(obj, objp, root, explizit)
    if not K: return dict(pfad=None, herkunft=None, grund="keine objekteigene Wolke (weder --wolke noch objekt.json kreis.wolke noch wolken.json-Quelle "
                                                                  "rahmen 'modell' .npy) - Verdeckung AUS", lage=None, rahmen=tr)
    if tr is None: return dict(pfad=None, herkunft=K[0][1], grund="keine K-Datei mit rahmen_verschiebung (Wolke nur im Kamerarahmen nutzbar) - Verdeckung AUS",
                               lage=None, rahmen=None)
    gruende = []
    for wp, herkunft in K:
        if not os.path.exists(wp): gruende.append(f"{herkunft}: Datei fehlt {wp}"); continue
        L = lage_pruefen(wp, stl, sc, tr, mesh=mesh); ok, g = urteil(L)
        if ok: return dict(pfad=wp, herkunft=herkunft, grund=g, lage=L, rahmen=tr)
        gruende.append(f"{herkunft} ({os.path.basename(wp)}): {g}")
    return dict(pfad=None, herkunft=None, grund="keine objekteigene Wolke besteht die Lagepruefung - Verdeckung AUS: " + "; ".join(gruende), lage=None, rahmen=tr)


def hinweis(w):
    """Eine Zeile fuer das Log (immer drucken, an wie aus)."""
    if w.get("pfad"): return f"Wolken-Verdeckung AN: {w['pfad']} ({w['herkunft']}; {w['grund']})"
    return f"HINWEIS Wolken-Verdeckung AUS: {w['grund']}"


if __name__ == "__main__":
    import argparse
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl"); ap.add_argument("--wolke"); ap.add_argument("--root")
    a = ap.parse_args()
    root = a.root or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    objp = os.path.join(root, "modelle", a.objekt, "objekt.json"); obj = json.load(open(objp))
    tr, n_mit, n_ohne = rahmen_der_kameras(objp, obj=obj, root=root)
    w = waehlen(obj, objp, root, _abs(a.stl or obj["stl"], root), tr, explizit=a.wolke)
    print(f"{a.objekt}: K mit rahmen_verschiebung {n_mit}, ohne {n_ohne}, Rahmen {tr}")
    print(hinweis(w)); print(json.dumps(w, ensure_ascii=False))
