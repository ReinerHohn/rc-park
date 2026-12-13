#!/usr/bin/env python3
"""test_anschlussdach_spaet_import.py - Klasse 'Stufe laeuft nie': bauteile.anschlussdach_spaet importiert tools/anschlussdach_mass.py; das darf im Generator-Python
(~/.venvs/rcpark, dort scheitert `import cv2` an numpy 2.x) KEIN cv2 verlangen (nur Geometrie: r_koerper, EIN). Test sperrt cv2 (sys.modules['cv2']=None) und baut
mit einer synthetischen gueltigen anschlussdach.json; Volumen muss wachsen. Laeuft nur mit den Importen des Generators (numpy, manifold3d), kein cv2-Zwang.
Verwandt: tools/anschlussdach_mass.py, tools/bauteile.py (anschlussdach_spaet), tools/test_anschlussdach.py. rc 0 = ok, 1 = Fehler."""
import sys, os, json, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
sys.modules["cv2"] = None                       # jeder 'import cv2' (auch lazy in Funktionen) -> ImportError
fehler = []
try:
    import anschlussdach_mass as AM
    assert hasattr(AM, "EIN") and callable(AM.r_koerper)
except Exception as e:
    print("ROT: import anschlussdach_mass ohne cv2:", type(e).__name__, str(e)[:120]); sys.exit(1)
try:
    import numpy as np, bauteile as B
    from manifold3d import Manifold as M
except Exception as e:
    print("uebersprungen (Generator-Importe fehlen):", e); sys.exit(0)
import gestalt_quelle as GQ
J = dict(gueltig=True, rund_id="rund0", wand=dict(fuss=[0.0, 3.0], d=[0.0, -1.0], e=[1.0, 0.0], abstand=2.0),
         schaft_profil=[[0.0, 1.0], [5.0, 1.0]], kegel=dict(r_traufe=1.0, z_traufe=5.0, z_spitze=8.0),
         querschnitt_wand=[[-1.0, 5.0], [0.0, 6.5], [1.0, 5.0]], seiten=dict(L=dict(n_fotos=4, gesehen=5, einigkeit=0.9), R=dict(n_fotos=4, gesehen=5, einigkeit=0.9)),
         tor=dict(anteil=0.8), annahmen=[], gestalt_quelle=None)
J["gestalt_quelle"] = dict(id="anschlussdach_rund0", werkzeug="anschlussdach_mass", art="foto", n_fotos=4, fotos_gesehen=5)
if not GQ.gueltig(J["gestalt_quelle"])[0]: print("ROT: gestalt_quelle ungueltig:", GQ.gueltig(J["gestalt_quelle"])[1]); sys.exit(1)
import pfade; d = pfade.temp_ordner(); p = os.path.join(d, "anschlussdach.json"); json.dump(J, open(p, "w"))
k0 = M.cube([4, 4, 1], True) if hasattr(M, "cube") else None
try:
    k1, bel = B.anschlussdach_spaet(k0, p)
except Exception as e:
    print("ROT: anschlussdach_spaet ohne cv2:", type(e).__name__, str(e)[:160]); sys.exit(1)
if not (k1.volume() > k0.volume()): print("ROT: Volumen waechst nicht", k0.volume(), k1.volume(), [b.get("hinweis") for b in bel][:1]); sys.exit(1)
import hashlib
md5 = lambda k: hashlib.md5(np.ascontiguousarray(k.to_mesh().vert_properties).tobytes() + np.ascontiguousarray(k.to_mesh().tri_verts).tobytes()).hexdigest()[:12]
k2, _ = B.anschlussdach_spaet(k0, os.path.join(d, "gibtsnicht.json"))            # Stufe AUS (Datei fehlt): unveraendert
J["gueltig"] = False; json.dump(J, open(p, "w")); k3, _ = B.anschlussdach_spaet(k0, p)   # ungueltig: unveraendert
if not (md5(k2) == md5(k0) == md5(k3)): print("ROT: Stufe AUS veraendert den Koerper"); sys.exit(1)
if md5(k1) == md5(k0): print("ROT: Stufe AN aendert nichts"); sys.exit(1)
print("md5 ohne Stufe", md5(k0), "mit Stufe", md5(k1))
print("OK anschlussdach_spaet ohne cv2: +%.3f m3" % (k1.volume() - k0.volume())); sys.exit(0)
