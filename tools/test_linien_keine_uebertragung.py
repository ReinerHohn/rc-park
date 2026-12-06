#!/usr/bin/env python3
"""test_linien_keine_uebertragung.py - Profil einer Seite wird nicht auf eine andere uebertragen (06.12.2026, KET104, Nutzerregel).

Fall Kette main1206b (audit/linien_auto.json): Gesims f03 West z 27,48-27,65 Ausladung 0,102 (Sweep-Median, 62 Fotos) wurde nach f00 Nord (z 27,59, 14 Fotos)
und f02 Ost (z 27,59, u -3,79..-0,54, 5 Fotos, 'weder Sweep noch kappa eindeutig') kopiert; dazu Gesims f01 -> f03 z 26,23. Soll: ohne eigene Messung
kein Bauteil auf der Seite, Grund in 'nicht_gebaut' und im Fotoauftrag; der Generator (bauteile.linien_aus_json) baut alte 'uebertragen'-Eintraege nicht.
< 1 s, CPU."""
import os, sys, json, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import linien_bauteile as L
fehler = []
DMIN = 0.07
gesims_f03 = dict(typ="gesims", art="gesims", u0=-5.1, u1=6.67, z0=27.482, z1=27.654, ausladung=0.102, profil=[[27.482, 0.0], [27.584, 0.102], [27.654, 0.102]],
                  fotos=62, kanten=[dict(z=27.584, aus="Sweep-Median (62 Fotos, q25 +0.03)")])
K_f02 = dict(z=27.591, u0=-3.79, u1=-0.54, fotos=5, punkte=54, w_med=-0.599, w_q25=-0.611, w_q75=-0.586, ausladung=None, ausladung_aus="weder Sweep noch kappa eindeutig",
             zustand="unbestimmt", kappa=dict(d=-0.101, streuung=0.691, fotos=6, d_wand=-0.543))
K_f00 = dict(K_f02, z=27.505, u0=-5.77, u1=4.48, fotos=14)
waende = {"f03": dict(bauteile=[gesims_f03], unbestimmt=[]), "f02": dict(bauteile=[], unbestimmt=[K_f02]), "f00": dict(bauteile=[], unbestimmt=[K_f00])}
fn = getattr(L, "unbestimmte_melden", None) or getattr(L, "ausladung_uebertragen")
fn(waende, DMIN)
for fid in ("f00", "f02"):
    W = waende[fid]
    if W["bauteile"]: fehler.append(f"{fid}: Bauteil ohne eigene Messung gebaut ({W['bauteile'][0].get('ausladung_aus')})")
    ng = W.get("nicht_gebaut") or []
    if len(ng) != 1 or "nicht gemessen" not in ng[0].get("grund", ""): fehler.append(f"{fid}: kein Grund 'nicht gemessen' in nicht_gebaut ({ng})")
    if not any("Ausladung an DIESER Wand nicht gemessen" in t for t in W.get("foto_auftrag", [])): fehler.append(f"{fid}: Fotoauftrag fehlt ({W.get('foto_auftrag')})")
if len(waende["f03"]["bauteile"]) != 1: fehler.append("f03: eigenes, gemessenes Gesims verloren")
if any(B.get("uebertragen") for W in waende.values() for B in W["bauteile"]): fehler.append("Bauteil mit 'uebertragen'")
if hasattr(L, "ausladung_uebertragen"): fehler.append("linien_bauteile.ausladung_uebertragen existiert noch")

# Generator: alter Eintrag 'uebertragen' wird nicht gebaut (Schutz gegen alte linien_auto.json)
try:
    import bauteile as BT
    Wd = BT.Wand([0, 0], [1, 0], aussen=[0, -1]); wand = Wd.kasten(0, 12, 0, 30, -1.0, 0.0)          # Wandquader wie test_linien_gedrehte_wand
    B_alt = dict(gesims_f03, u0=1.0, u1=11.0, uebertragen="f03", ausladung_aus="uebertragen von f03")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "linien_auto.json")
        json.dump(dict(fassaden={"f02": dict(o=[0, 0], d=[1, 0], n=[0, -1], bauteile=[B_alt], balkenkoepfe=[])}), open(p, "w"))
        k, bel = BT.linien_aus_json(wand, p)
        el = [str(b.get("element", "")) for b in bel]
        if any("NICHT gebaut" not in e for e in el): fehler.append(f"Generator baut uebertragenes Profil: {el}")
        if not any("Profil von Wand f03" in e and "NICHT gebaut" in e for e in el): fehler.append(f"Generator: kein Beleg 'NICHT gebaut (Profil von Wand f03 ...)' ({el})")
except ImportError as e:
    print(f"HINWEIS Generator-Teil uebersprungen ({e}) - mit tools/py starten")
for f in fehler: print("FEHLER", f)
print(f"test_linien_keine_uebertragung: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
