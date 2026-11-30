#!/usr/bin/env python3
"""test_bauart_invarianten.py - Bauart-Invarianten (tools/bauart_invarianten.py) synthetisch, ohne GPU, < 10 s (30.11.2026).
 1. Traufkasten: geschlossener Kastenring (Stirn + Untersicht an allen 4 Seiten) GRUEN; Ring ohne Untersicht an einer Seite ROT (Kasten offen).
 2. Haube: Drehkoerper mit nach aussen geschweifter Flanke GRUEN; Kegel ROT.
 3. Zeltdach: Pyramide mit Plateau unter der Laterne GRUEN, spitze Pyramide ROT.
 4. Zuordnung: unbekannte Zone und Einzelteil-Zone -> keine Pruefung (None).
Python: /media/oem/scan/venv-seg/bin/python -I tools/test_bauart_invarianten.py"""
import os, sys
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauart_invarianten as BI

F = []
def pruef(ok, t):
    print(("OK   " if ok else "FEHL ") + t)
    if not ok: F.append(t)


def kastenring(offen_seite=None, L=60.0, a=4.0, h=2.0, z=100.0):
    """Ring aus 4 Traufkaesten um ein Quadrat (Wand bei +-L/2), Ausladung a, Stirnhoehe h. offen_seite: dort nur Dach + Stirn (keine Untersicht)."""
    teile = []
    for k, (e, t) in enumerate((((1, 0), (0, 1)), ((-1, 0), (0, 1)), ((0, 1), (1, 0)), ((0, -1), (1, 0)))):
        e = np.array(e, float); t = np.array(t, float); o = e * L / 2
        if k == offen_seite:   # nur Stirnbrett (duenne senkrechte Platte) + Dachplatte
            st = trimesh.creation.box((1.0 if e[0] else L + 2 * a, L + 2 * a if e[0] else 1.0, h)); st.apply_translation([*(o + e * (a - 0.5)), z + h / 2])
            da = trimesh.creation.box((a if e[0] else L + 2 * a, L + 2 * a if e[0] else a, 0.6)); da.apply_translation([*(o + e * a / 2), z + h + 0.3])
            teile += [st, da]
        else:
            b = trimesh.creation.box((a if e[0] else L + 2 * a, L + 2 * a if e[0] else a, h)); b.apply_translation([*(o + e * a / 2), z + h / 2]); teile.append(b)
    return trimesh.util.concatenate(teile)


def dreh(profil, n=48):
    """Drehkoerper aus [(r, z)] (von unten nach oben, r=0 oben)."""
    return trimesh.creation.revolve(np.array(profil, float), sections=n)


r1 = BI.pruefen(None, "traufkasten_z376-382", mesh=kastenring())
r2 = BI.pruefen(None, "traufkasten_z376-382", mesh=kastenring(offen_seite=2))
pruef(r1["ok"] and not r2["ok"] and any("offen" in v for v in r2["verstoss"]),
      f"Traufkasten geschlossen {r1['ok']} {r1['werte']['seiten']}, eine Seite offen {r2['ok']} {r2['verstoss'][:2]}")
kv = kastenring(); kv.invert()   # V3 ist aus offenen Blechen mit teils verdrehten Normalen gebaut: Urteil darf vom Normalenvorzeichen nicht abhaengen
r3 = BI.pruefen(None, "traufkasten_z376-382", mesh=kv)
pruef(r3["ok"], f"Traufkasten mit verdrehten Normalen weiter geschlossen: {r3['ok']} {r3['verstoss'][:2]}")

t = np.linspace(0, 1, 30)
kegel = [(0, 0)] + [(20 * (1 - s), 5 + 20 * s) for s in t]
haube = [(0, 0)] + [(20 * (1 - s) + 4.0 * np.sin(np.pi * s), 5 + 20 * s) for s in t]   # Flanke 4 mm nach aussen geschweift
os.environ["RCPARK_BAUART_ANNAHME"] = "1"   # Messung selbst pruefen (Regel ist ANNAHME, siehe 2b)
rk, rh = BI.pruefen(None, "rund_rund0_dach", mesh=dreh(kegel)), BI.pruefen(None, "rund_rund0_dach", mesh=dreh(haube))
pruef(not rk["ok"] and rh["ok"], f"Haube: Kegel {rk['ok']} {rk['werte'].get('ausschwung_mm')} mm, geschweift {rh['ok']} {rh['werte'].get('ausschwung_mm')} mm")
os.environ.pop("RCPARK_BAUART_ANNAHME")
rk2 = BI.pruefen(None, "rund_rund0_dach", mesh=dreh(kegel))
pruef(rk2["ok"] and rk2["hinweis"] and rk2.get("annahme"), f"2b. Haube-Regel am Foto widerlegt -> ohne Schalter nur Hinweis, kein Befund ({rk2['ok']}, {rk2.get('hinweis')})")

spitz = [(0, 0), (30, 0), (30, 10), (0, 40)]
plateau = [(0, 0), (30, 0), (30, 10), (6, 34), (6, 34.01), (0, 34.02)]
os.environ["RCPARK_BAUART_ANNAHME"] = "1"
zs, zp = BI.pruefen(None, "dach_z370-532", mesh=dreh(spitz, 4)), BI.pruefen(None, "dach_z370-532", mesh=dreh(plateau, 4))
os.environ.pop("RCPARK_BAUART_ANNAHME")
pruef(not zs["ok"] and zp["ok"], f"Zeltdach: spitz {zs['ok']} {zs['werte']}, mit Plateau {zp['ok']} {zp['werte']}")

pruef(BI.pruefen(None, "fenster_f01", mesh=kastenring()) is None and BI.pruefen(None, "traufkasten_z376-382~u1w2z3", mesh=kastenring()) is None,
      "unbekannte Zone und Einzelteil-Zone werden nicht geprueft")
# 5. Fotoauftrag Bauart: Profil aus 3 Richtungen >= 60 Grad auseinander, fast waagrecht; Untersicht je unbelegter Seite steil von unten
import foto_auftrag_bauart as FAB, math
R = dict(mitte_utm=[414525.9, 5316153.75], xhat_utm=[-0.2426, 0.9701], yhat_utm=[-0.9701, -0.2426])
J = {}
for i, w in enumerate(range(0, 360, 30)):   # Fotos rundum, steil von unten aus 11 m
    b = np.array([math.cos(math.radians(w)) * 0.6, math.sin(math.radians(w)) * 0.6, -0.8])
    J[f"f{i}"] = dict(mk_px=100, blick=b.tolist(), rot=[dict(xyz=[0, 0, 14.0])], groesse=dict(tiefe_m=11.0, px_je_m=250.0 - i))
A = FAB.profil(R, "rund_rund0_dach", J, 1)
ws = [math.degrees(math.atan2(a["standort"][1], a["standort"][0])) for a in A]
abst = min(abs((x - y + 180) % 360 - 180) for i, x in enumerate(ws) for y in ws[i + 1:]) if len(ws) > 1 else 0
pruef(len(A) == 3 and abst >= 60 and all(a["hoehenwinkel_grad"] <= FAB.PROFIL_GRAD + 1e-6 for a in A),
      f"Fotoauftrag Profil: {len(A)} Richtungen, kleinster Abstand {abst:.0f} Grad, Hoehenwinkel {[a['hoehenwinkel_grad'] for a in A]}")
ring = kastenring(); ring.apply_scale(0.087); ring.apply_translation([0, 0, 30.0])
A2 = FAB.untersicht(R, "traufkasten_z376-382", {"steil": dict(mk_px=100, blick=[0.42, 0.0, -0.906], rot=[dict(xyz=[0, 0, 38.0])], groesse=dict(tiefe_m=30.0, px_je_m=120.0))}, ring, 1)
pruef(sum(1 for a in A2 if a.get("belegt")) >= 1 and sum(1 for a in A2 if a.get("nr")) >= 2,
      f"Fotoauftrag Untersicht: belegt {[a['seite_rahmen'] for a in A2 if a.get('belegt')]}, Auftraege {[a['seite_rahmen'] for a in A2 if a.get('nr')]}")
print("FEHLER:", len(F)); sys.exit(1 if F else 0)
