#!/usr/bin/env python3
"""test_foto_suche.py - Schnelltest fuer tools/fotowahl.py + tools/foto_suche.py (03.12.2026 Methodenwechsel; 04.12. Kantenwahl aus der Bauart).
1. Rechenteile ohne Bild: Peilstrahl-Triangulation (_strahl_ls); Zuordnung mit Suchfenster + Doppelkante (Laibung + Gewaende-Aussenkante beide erwartet ->
   fehlt die Laibung, bleibt sie LEER statt die Aussenkante zu nehmen); Tiefen-Mass nur mit BEIDEN Kanten trianguliert (_wert_tiefe); erwartete Kanten
   nur aus tools/bauart_kanten.py (Tor: Rahmen + Gewaende, Uhr: Umriss + Ringe, Ziel richtig gesetzt).
2. Synthetik (tests/synth_foto_suche.py, GPU wenn da): (b) Nische, Start 0,6 m daneben, verwackeltes + 75-Grad-Foto -> Fotowahl wirft beide mit Grund raus,
   u0 <= 1 cm; TOR mit Gewaende in Mauerwerk + durchgehender Fuge 0,2 m neben der Laibung, lichte Weite im Startmodell 0,4 m falsch -> Breite <= 1 cm
   (Stand e34c2f034: +31,9 cm = Fuge statt Laibung). Vollvergleich ALT/NEU: tests/synth_foto_suche.py.
rc 0 = gruen."""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HIER)
for p in (HIER, os.path.join(ROOT, "tests")):
    if p not in sys.path: sys.path.insert(0, p)
import foto_suche as FS

F = 0
def pruef(ok, text):
    global F
    print(("ok    " if ok else "FEHLER ") + text)
    F += (not ok)

# 1a Triangulation: Punkt (u 1,0 / w 0,3) aus drei Kameras
P = np.array([1.0, 0.3]); cams = [(-5.0, 10.0), (0.0, 10.0), (6.0, 9.0)]
obs = [(c[0] + (P[0] - c[0]) * (c[1] - 0.0) / (c[1] - P[1]), 0.0) for c in cams]          # Peilpunkt auf der Ebene w 0
X, r, cov = FS._strahl_ls(cams, obs)
pruef(np.allclose(X, P, atol=1e-6), f"Triangulation (u, w) = {np.round(X, 4).tolist()} (wahr [1.0, 0.3])")

# 1b Zuordnung mit Doppelkante: Muster Rahmen +-1,5 (Ziel) + Gewaende-Aussenkante +-1,9; Startmodell 0,3 m daneben
def ek(name, lage, ziel): return dict(name=name, art="senkrecht", lage=lage, bereich=[0, 3], w=0.0, w_alt=[0.0], kantenart="rahmen", ziel=ziel)
E = [ek("rahmen:links", -1.5, True), ek("rahmen:rechts", 1.5, True), ek("gewaende:links", -1.9, False), ek("gewaende:rechts", 1.9, False)]
def kand(lagen): K = [dict(lage=x, w=0.0, c=0.9) for x in lagen]; return {e["name"]: [dict(c) for c in K] for e in E}
wahl, info = FS.zuordnen(E, kand([-1.2, -1.6, 1.8, 2.2]))
pruef(wahl is not None and wahl["rahmen:links"]["lage"] == -1.2 and wahl["rahmen:rechts"]["lage"] == 1.8 and wahl["gewaende:links"]["lage"] == -1.6,
      f"Zuordnung Laibung + Gewaende (Doppelkante) mit gemeinsamer Verschiebung: {None if wahl is None else {k: (v or {}).get('lage') for k, v in wahl.items()}}")
wahl, info = FS.zuordnen(E, kand([-1.6, 1.8, 2.2]))                                         # linke Laibung fehlt (echt Schwabentor 04.12.)
pruef(wahl is not None and wahl["rahmen:links"] is None and (wahl["gewaende:links"] or {}).get("lage") == -1.6 and "rahmen:links" in info["fehlt"],
      f"fehlende Laibung bleibt LEER (nicht die Gewaende-Aussenkante): {None if wahl is None else {k: (v or {}).get('lage') for k, v in wahl.items()}} {info.get('fehlt')}")
K_ = kand([-1.2, -1.0, 1.8]); K_["rahmen:links"][0]["zulaessig"] = {"rahmen:links": False}
wahl, info = FS.zuordnen(E, K_)
pruef(wahl is not None and (wahl["rahmen:links"] or {}).get("lage") != -1.2, f"als Fuge gesperrter Kandidat wird nicht genommen: {None if wahl is None else (wahl['rahmen:links'] or {}).get('lage')}")
# 1c (04.12.2026 echt seitenkante: Sohle Nische + Oeffnung = zwei Kanten GLEICHER Lage, ein Kantenpaar 2,35 m hoeher gewann -> z0 +2,35 m):
# Verschiebung einer Gruppe hoechstens RAND_M; nahes Paar (Nische 0,1 m tiefer) wird genommen, fernes nie
def eh(name, w): return dict(name=name, art="waagerecht", lage=23.5, bereich=[-3, -1], w=w, w_alt=[w], kantenart="umriss", ziel=True)
E2 = [eh("nische:unten", 0.0), eh("oeffnung:unten", -0.1)]
K2 = [dict(lage=25.85, w=0.0, c=0.95), dict(lage=25.85, w=-0.1, c=0.95)]
wahl, info = FS.zuordnen(E2, {e["name"]: [dict(c) for c in K2] for e in E2})
pruef(wahl is None or all(v is None for v in wahl.values()), f"Sohlen-Paar 2,35 m daneben (> RAND_M) wird NICHT zugeordnet: {None if wahl is None else {k: (v or {}).get('lage') for k, v in wahl.items()}}")
K2 += [dict(lage=23.42, w=0.0, c=0.8)]
wahl, info = FS.zuordnen(E2, {e["name"]: [dict(c) for c in K2] for e in E2})
pruef(wahl is not None and (wahl["nische:unten"] or {}).get("lage") == 23.42, f"nahe Sohle (-0,08 m) wird genommen: {None if wahl is None else {k: (v or {}).get('lage') for k, v in wahl.items()}}")
fe = FS.suchfenster(E)
pruef(abs(fe["rahmen:links"][0] + 0.2) < 1e-9 and abs(fe["rahmen:links"][1] - 1.0) < 1e-9, f"Suchfenster bis zur Mitte zur naechsten erwarteten Kante: {fe['rahmen:links']}")

# 1c Tiefe nur mit beiden Kanten trianguliert
m1 = dict(urteil="gemessen", lage=0, w=1.3, se_w=0.01, fotos=["a"]); m2 = dict(urteil="gemessen", lage=1, w=1.8, se_w=None, fotos=["b"])
pruef(FS._wert_tiefe({"links": m1, "rechts": m2}, 0.0) is None, "Ausladung mit nur einer triangulierten Kante -> kein Mass")
pruef(abs(FS._wert_tiefe({"links": m1, "rechts": dict(m1, w=1.32)}, 0.0)["wert"] - 1.31) < 1e-6, "Ausladung aus zwei triangulierten Kanten")

# 1d erwartete Kanten nur aus bauart_kanten (Massliste in tempdir)
import synth_foto_suche as T
import pfade
tmp = pfade.temp_ordner("test_fs_")
J = T.tor_massliste(0.0, 0.0); json.dump(J, open(os.path.join(tmp, "oeffnungen_auto.json"), "w"))
Ek, ka, re_ = FS.erwartete_kanten(J, "audit/oeffnungen_auto.json", "f00/oeffnungen/0/breite", audit_dir=tmp)
zl = sorted(e["lage"] for e in (Ek or []) if e["ziel"]); ml = sorted(e["lage"] for e in (Ek or []) if not e["ziel"])
pruef(Ek is not None and np.allclose(zl, [-T.T_L, T.T_L], atol=1e-3) and np.allclose(ml, [-T.T_L - T.T_G, T.T_L + T.T_G], atol=1e-3)
      and all(e["art"] == "senkrecht" for e in Ek),
      f"Tor: Ziel = Rahmen {zl}, Musterkanten = Gewaende-Aussenkante {ml} (aus bauart_kanten)")
U = {"f00": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], uhren=[dict(u=0.1, z=30.0, d_aussen=5.0, d_innen=3.2)])}
json.dump(U, open(os.path.join(tmp, "uhren_auto.json"), "w"))
Ek, ka, re_ = FS.erwartete_kanten(U, "audit/uhren_auto.json", "f00/uhren/0/d_aussen", audit_dir=tmp)
zr = [e["lage"][2] for e in (Ek or []) if e["ziel"]]
pruef(Ek is not None and all(e["art"] == "kreis" for e in Ek) and len(zr) == 1 and abs(zr[0] - 2.5) < 1e-3 and len(Ek) >= 2,
      f"Uhr: Ziel = Umriss r {zr}, weitere Ringe als Musterkanten {[round(e['lage'][2], 3) for e in (Ek or []) if not e['ziel']]}")

# 2 Synthetik Fall (b) + Tor
fp, fotos = T.satz("b")
v, out, w = T.neu(fotos, 0.6)
aus = out["fotowahl"]["ausgeschlossen"]
pruef("verwackelt" in aus and "unscharf" in aus["verwackelt"], f"Fotowahl: verwackeltes Foto raus ({aus.get('verwackelt')})")
# 04.12.2026 Fotowahl je Zielkante: fuer die Zielkante (Nischenkante in der Wandebene, Blick frontal) ist das 75-Grad-Foto zu schraeg; fuer die rechte
# Fensterlaibung (vertieft, Blick von links aussen) ist es eine gute Sicht - deshalb je Kante pruefen, nicht fuer die ganze Zone
jk = out["fotowahl"].get("je_kante") or {}; zk = jk.get("nische:umriss:links") or {}
pruef("schraeg75" not in (zk.get("gewaehlt") or ["schraeg75"]) and zk.get("aus_gruende", {}).get("zu schraeg", 0) >= 1,
      f"Fotowahl je Zielkante: 75-Grad-Foto fuer die Nischenkante raus ({zk.get('aus_gruende')}; gewaehlt {zk.get('gewaehlt')})")
pruef(sum(1 for n in aus if n.startswith("f")) == 0, f"Fotowahl: kein scharfes Foto f0..f8 raus ({ {n: a[:30] for n, a in aus.items() if n.startswith('f')} })")
pruef(v is not None and abs(v - T.WAHR_U0) <= T.GRENZE_M, f"Nische u0 vom Foto aus: {v} (wahr {T.WAHR_U0}, Start {T.WAHR_U0 + 0.6}, Grenze {T.GRENZE_M} m)")
fp, fotos = T.satz_tor()
v, out, w = T.neu_tor(fotos, 0.0, 0.4, tmp)
pruef(v is not None and abs(v - 2 * T.T_L) <= T.GRENZE_M,
      f"Tor mit Fuge {T.T_FUGE} m neben der Laibung, lichte Weite 0,4 m falsch: Breite {v} (wahr {2 * T.T_L}, Grenze {T.GRENZE_M} m; e34c2f034: +31,9 cm)")
print(f"{F} Fehler")
sys.exit(1 if F else 0)
