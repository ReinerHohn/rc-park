#!/usr/bin/env python3
"""bild_cache.py - cv2.imread mit Prozess-Cache fuer grosse Bilder (05.12.2026, Laufzeit LZ1, Hausregel "doppelte Arbeit eliminieren").
Verwandt: tools/bau_cache.py, tools/stufen_cache.py (Cache-Muster)
Vorlaeufer: keiner (neu 05.12.; cv2.imread-Ersatz)

Anlass (Profil Kette auto12050603, nur imread): fenster_form_tor 24 von 54 s, bauplan_oeffnung_bauart 23 von 25 s, bauplan_linien 19 s, oeffnungen_wandbild 6,6 s: DIESELBEN
grossen Einzelfoto-Orthos (3800 x 1300 PNG, ~35 ms Entkodierung, nicht GPU-faehig: zlib) wurden je Zone/Foto/Fassade erneut gelesen (605 Aufrufe auf wenige Dutzend Dateien).
installieren() ersetzt cv2.imread im Prozess durch eine Fassung mit LRU-Cache: Schluessel (absoluter Pfad, mtime_ns, Groesse, flags), nur Dateien >= MIN_BYTES,
Rueckgabe immer eine KOPIE (Aufrufer duerfen veraendern; Ergebnis bitgleich zum frischen Lesen). cv2.imwrite auf einen gecachten Pfad verwirft den Eintrag.
Schalter RCPARK_BILD_CACHE_MB (Standard 1200; 0 = aus, altes Verhalten). Nicht lesbare Dateien (None) werden nie gecacht. Idempotent.
  import bild_cache; bild_cache.installieren()      # am Anfang eines Werkzeugs bzw. in einem Modul, das Bilder liest
  bild_cache.statistik() -> dict(treffer, fehlt, mb, eintraege)
"""
import os, collections
import numpy as np

MB = float(os.environ.get("RCPARK_BILD_CACHE_MB", "1200"))
MIN_BYTES = 150_000
_C = collections.OrderedDict(); _S = dict(treffer=0, fehlt=0, bytes=0); _ORIG = {}


def _schluessel(p, flags):
    try:
        st = os.stat(p)
    except (OSError, TypeError, ValueError):
        return None
    if st.st_size < MIN_BYTES: return None
    return (os.path.abspath(p), st.st_mtime_ns, st.st_size, int(flags))


def _imread(p, flags=1):
    k = _schluessel(p, flags) if MB > 0 else None
    if k is not None and k in _C:
        _C.move_to_end(k); _S["treffer"] += 1; return _C[k].copy()
    im = _ORIG["imread"](p, flags)
    if k is not None and im is not None and isinstance(im, np.ndarray):
        _S["fehlt"] += 1
        if im.nbytes <= MB * 2 ** 20 * 0.5:
            _C[k] = im.copy(); _S["bytes"] += im.nbytes
            while _S["bytes"] > MB * 2 ** 20 and len(_C) > 1:
                _, alt = _C.popitem(last=False); _S["bytes"] -= alt.nbytes
    return im


def _imwrite(p, *a, **kw):
    ok = _ORIG["imwrite"](p, *a, **kw)
    try:
        ap = os.path.abspath(p)
        for k in [k for k in _C if k[0] == ap]: _S["bytes"] -= _C.pop(k).nbytes
    except Exception: pass
    return ok


def installieren():
    try: import cv2
    except ImportError: return False                                  # Generator-Umgebung ohne cv2: nichts zu tun
    if MB <= 0 or _ORIG: return False
    _ORIG["imread"] = cv2.imread; _ORIG["imwrite"] = cv2.imwrite; cv2.imread = _imread; cv2.imwrite = _imwrite
    return True


def deinstallieren():
    import cv2
    if _ORIG: cv2.imread = _ORIG.pop("imread"); cv2.imwrite = _ORIG.pop("imwrite")
    _C.clear(); _S.update(treffer=0, fehlt=0, bytes=0)


def statistik():
    return dict(treffer=_S["treffer"], fehlt=_S["fehlt"], mb=round(_S["bytes"] / 2 ** 20, 1), eintraege=len(_C))
