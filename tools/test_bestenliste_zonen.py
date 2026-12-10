#!/usr/bin/env python3
"""test_bestenliste_zonen.py - ZONEN-TOR des Bestenliste-Tors (10.12.2026, Planschritt S03, Nutzer-JA "Merge-Tor je Zone").
Klasse: ein Teilbau/Fix, der nur eine Zone aendert, wird durch fremde, GEERBTE rote Regionen blockiert (29 Kurzketten rot seit 07.12., ~29 h, nie gemergt;
kurz_20261210_091653/095354 hatten ein STL BITGLEICH mit ihrem Vorlauf und waren trotzdem mit 16-18 Regionen rot).
Ohne Rendern, ohne GPU (kuenstliche Dreiecke/Regionen); ALTER Code (ohne zonen_urteil) = ROT, nicht Absturz.
  1 Nullbeweis/Guard: ohne --vorlauf_gepaart kein Zonen-Tor (zonen_vorbereiten None); Vorlauf-STL fehlt -> aktiv False, rot = globales Rot (Rueckfall)
  2 Zone leer (bitgleiches STL) -> 0 ROT, ALLE globalen Rot in 'geerbt' (nie verschwiegen)
  3 viele Varianten in EINEM Urteil: (a) in Zone schlechter als Vorlauf UND Bestenliste -> ROT; in Zone nur gegen Vorlauf -> nur_vorlauf;
    in Zone Geometrie <= TOL_M -> unter_tol (S01: 2-4 cm p90 = Lineal); (b) ausserhalb der Zone schlechter als Vorlauf -> WARNUNG (warnung_ausserhalb,
    sperrt nicht; Folgeauftrag S03 10.12.: Geometrie dort unveraendert = Verdeckung/Lineal, G1/G2 x-7.5 y9.3 z20); nur (b) -> rot leer (rc 0); unter MELDE_M -> nicht rot;
    globales Rot ohne Gegenstueck -> geerbt; Gegenprobe: globales Rot am Ort eines (a)-Rots steht NICHT zusaetzlich in geerbt
  4 Geometrie: stl_zone bitgleich/Eckreihenfolge -> leer; ein verschobenes Dreieck -> Zone nur dort (in_zone nah ja, fern nein); geo_abstand 0 / Versatz / einseitig inf
  5 Quelltext: zonen_urteil/stl_zone/in_zone ohne Bauteil-Literale (Zone aus Daten)
  6 Kurzkette: gepaarter_vorlauf nimmt den Vorfahr-Lauf mit STL, verweigert Teilstand/fehlendes STL (-> globales Urteil); bestenliste_pruefung reicht
    --vorlauf_gepaart weiter, meldet Zonen-ROT als 'ZONEN-TOR', gruenes Zonen-Urteil mit geerbten Regionen -> keine Rot-Zeile, aber info.geerbt gefuellt
  7 kette_urteil/messpruefer lesen 'rot_global' (Ampel/Zeitreihe bleiben global)
rc 0 = gruen, 1 = FEHLER."""
import os, sys, json, re, tempfile, inspect
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import bestenliste_tor as BT

fehler = []
def pruef(bed, text):
    if not bed: fehler.append(text); print("FEHLER:", text)

if not hasattr(BT, "zonen_urteil"):
    print("FEHLER: bestenliste_tor.zonen_urteil fehlt - Bestenliste-Tor urteilt nur global (geerbte Regionen sperren jeden Zweig)"); sys.exit(1)

def reg(x, y, z, laenge, urteil="schlechter", h=0.5):
    return dict(urteil=urteil, mitte=[x, y, z], kasten=[[x - h, y - h, z - h], [x + h, y + h, z + h]], laenge_m=laenge, n_schlechter=9, n_besser=2,
                fotos_schlechter=[f"f{i}" for i in range(9)])

def glob_rot(x, y, z, laenge, refs=("main1206d",)):
    r = reg(x, y, z, laenge); return dict(kennung=BT.kennung(r), mitte=r["mitte"], kasten=r["kasten"], laenge_m=laenge, n_schlechter=9, n_besser=2,
                                         referenzen=list(refs), text=f"{BT.kennung(r)}: SCHLECHTER", fotos_schlechter=[])

TOL = BT._zkonst()[0]

# 1 Nullbeweis / Guard
pruef(BT.zonen_vorbereiten(None, __file__) is None, "ohne --vorlauf_gepaart wird ein Zonen-Tor aufgebaut (voller Lauf muss das alte Urteil behalten)")
E = dict(rot=[glob_rot(0, 0, 0, 50)], gedeckt=[], unter_schwelle=[])
ZG = BT.zonen_vorbereiten("/gibt/es/nicht.stl", __file__)
Z = BT.zonen_auswerten(ZG, E, [], __file__, {}, [])
pruef(Z["aktiv"] is False and Z["rot"] is E["rot"] and "NICHT BESTIMMBAR" in Z["zeile"], f"fehlender Vorlauf-STL faellt nicht laut auf das globale Urteil zurueck: {Z.get('zeile')}")

# 2 Zone leer
with tempfile.TemporaryDirectory() as td:
    a = os.path.join(td, "a.stl"); b = os.path.join(td, "b.stl"); open(a, "wb").write(b"X" * 100); open(b, "wb").write(b"X" * 100)
    ZG = BT.zonen_vorbereiten(b, a); Z = BT.zonen_auswerten(ZG, dict(rot=[glob_rot(0, 0, 0, 50), glob_rot(9, 0, 0, 20)], gedeckt=[], unter_schwelle=[]), [], a, {}, [])
    pruef(ZG.get("gleich") and Z["aktiv"] and Z["rot"] == [] and len(Z["geerbt"]) == 2,
          f"bitgleiches STL (Fall 091653/095354): Zonen-Tor nicht gruen oder geerbte Regionen verschwiegen: rot {len(Z['rot'])}, geerbt {len(Z['geerbt'])}")

# 3 viele Varianten in einem Urteil
ZONE = [[[-1, -1, -1], [1, 1, 1]], [[19, -1, -1], [21, 1, 1]], [[39, -1, -1], [41, 1, 1]], [[59, -1, -1], [61, 1, 1]]]
zone_fn = lambda k: any(BT._ueberlappt(k, z, BT._zkonst()[1]) for z in ZONE)
GEO = {(0, "vorlauf_gepaart"): 0.6, (0, "main1206d"): 0.6, (20, "vorlauf_gepaart"): 0.5, (20, "main1206d"): 0.05, (40, "vorlauf_gepaart"): 0.03,
       (60, "vorlauf_gepaart"): 0.4}
geo_fn = lambda k, rn: GEO.get((round((k[0][0] + k[1][0]) / 2), rn), float("inf"))
E = dict(rot=[glob_rot(0, 0, 0, 80, ("main1206d", "vorlauf")), glob_rot(20, 0, 0, 30), glob_rot(100, 0, 0, 40), glob_rot(-50, 5, 5, 12, ("vorlauf",))],
         gedeckt=[], unter_schwelle=[])
RG = [reg(0, 0, 0, 60), reg(20, 0, 0, 25), reg(40, 0, 0, 30), reg(60, 0, 0, 15), reg(80, 0, 0, 22), reg(0, 0, 0, 5, h=0.2), reg(120, 0, 0, 40, urteil="besser")]
U = BT.zonen_urteil(E, RG, zone_fn, geo_fn)
ort = lambda L: sorted(round(e["mitte"][0]) for e in L)
pruef(ort(U["rot"]) == [0], f"sperrende Regionen falsch (erwartet nur (a) x0; (b) x80 warnt nur): {ort(U['rot'])}")
pruef(any(e["mitte"][0] == 0 and e["grund"].startswith("(a)") for e in U["rot"]), "(a) in der Zone schlechter als Vorlauf UND Bestenliste nicht ROT")
W = U.get("warnung_ausserhalb") or []
pruef(ort(W) == [80] and all(e["grund"].startswith("(b)") for e in W), f"(b) ausserhalb der Zone nicht als warnung_ausserhalb (sichtbar, sperrt nicht): {ort(W)}")
Ub = BT.zonen_urteil(dict(rot=[], gedeckt=[], unter_schwelle=[]), [reg(80, 0, 0, 22)], zone_fn, geo_fn)
pruef(Ub["rot"] == [] and len(Ub.get("warnung_ausserhalb") or []) == 1,
      f"nur (b) vorhanden: rot nicht leer (rc waere 5) oder Warnung verschwiegen: rot {len(Ub['rot'])}, warn {len(Ub.get('warnung_ausserhalb') or [])}")
src_p = inspect.getsource(BT.pruefen)
pruef("warnung_ausserhalb" in src_p and "BESTENLISTE WARNUNG AUSSERHALB" in src_p, "pruefen() druckt die (b)-Warnungen nicht bzw. ERGEBNIS-Zeile ohne Warnzahl")
pruef(ort(U["nur_vorlauf"]) == [20, 60], f"in der Zone nur gegen den Vorlauf schlechter (Referenz dort <= TOL_M bzw. keine) falsch: {ort(U['nur_vorlauf'])}")
pruef(ort(U["unter_tol"]) == [40], f"Geometrie <= TOL_M {TOL} vom Vorlauf (Lineal-Rauschen) sperrt oder fehlt: {ort(U['unter_tol'])}")
pruef(ort(U["unter_schwelle_vorlauf"]) == [0], f"Region unter MELDE_M nicht als unter_schwelle_vorlauf: {ort(U['unter_schwelle_vorlauf'])}")
pruef(ort(U["geerbt"]) == [-50, 20, 100], f"geerbte globale Rot falsch/verschwiegen (erwartet x -50, 20, 100, NICHT x0): {ort(U['geerbt'])}")
pruef(all("grund_geerbt" in e for e in U["geerbt"]), "geerbte Regionen ohne Grund")
U0 = BT.zonen_urteil(E, [], lambda k: False, lambda k, r: 1.0)
pruef(U0["rot"] == [] and len(U0["geerbt"]) == len(E["rot"]), "nichts gegen den Vorlauf schlechter: Zonen-Tor nicht gruen oder geerbte nicht vollstaendig")

# 4 Geometrie
rng = np.random.default_rng(1); T = rng.random((400, 3, 3)) * 10
pruef(BT.stl_zone(T, T.copy())["status"] == "leer", "bitgleiche Dreiecke ergeben eine Zone")
pruef(BT.stl_zone(T[:, [2, 0, 1]], T)["status"] == "leer", "andere Eckreihenfolge desselben Dreiecks ergibt eine Zone")
T2 = T.copy(); T2[7] += 3.0; Zo = BT.stl_zone(T2, T)
pruef(Zo["status"] == "ok" and Zo["geaendert_neu"] == 1 and Zo["geaendert_vor"] == 1, f"verschobenes Dreieck nicht genau einmal je Seite in der Zone: {Zo['geaendert_neu']}/{Zo['geaendert_vor']}")
c = T2[7].mean(0); k_nah = [list(c - 0.1), list(c + 0.1)]; k_fern = [[100, 100, 100], [101, 101, 101]]
pruef(BT.in_zone(Zo, k_nah) and not BT.in_zone(Zo, k_fern), "in_zone: Kasten am geaenderten Dreieck nicht in der Zone bzw. ferner Kasten in der Zone")
# 4b Belegungsraster + Hashbaum (Nutzer-Idee 10.12.): gleiche Form anders trianguliert = Zone leer; echte Aenderung = Zone nur dort; Blattgroesse egal
cz = rng.random((3000, 1, 3)) * 8; Tk = cz + rng.random((3000, 3, 3)) * 0.3
pruef(BT.zone_raster(Tk, Tk.copy())["status"] == "leer", "Raster: gleiches STL ergibt eine Zone (Wurzel muss gleich sein)")
mk = (Tk + np.roll(Tk, -1, axis=1)) / 2
Sk = np.concatenate([np.stack([Tk[:, 0], mk[:, 0], mk[:, 2]], 1), np.stack([mk[:, 0], Tk[:, 1], mk[:, 1]], 1), np.stack([mk[:, 2], mk[:, 1], Tk[:, 2]], 1), mk])
Zs = BT.zone_raster(Sk, Tk)
pruef(Zs["status"] == "leer", f"Raster: dieselbe Flaeche neu trianguliert (je Dreieck 4) ergibt Zone ({Zs['zellen_geaendert']} Zellen) - Dreiecks-Hash-Fehler")
pruef(BT.stl_zone(Sk, Tk)["status"] == "ok", "Gegenprobe: Dreiecks-Diff muesste die Neu-Triangulation als Zone sehen (sonst beweist der Rastertest nichts)")
Tm = Tk.copy(); Tm[11] += [0.0, 0.0, 2.0]; Zm = BT.zone_raster(Tm, Tk)
c11 = Tm[11].mean(0)
pruef(Zm["status"] == "ok" and BT.in_zone(Zm, [list(c11 - 0.05), list(c11 + 0.05)], rand=0.1) and not BT.in_zone(Zm, [[50, 50, 50], [51, 51, 51]]),
      f"Raster: 2 m verschobenes Dreieck nicht (nur) dort in der Zone: {Zm['status']} {Zm['zellen_geaendert']}")
Zm4 = BT.zone_raster(Tm, Tk, block=4)
pruef(sorted(map(tuple, Zm4["punkte"].round(4))) == sorted(map(tuple, Zm["punkte"].round(4))), "Raster: Ergebnis haengt an der Blattgroesse des Hashbaums")
Q = np.array([[[0, 0, 0], [2, 0, 0], [0, 2, 0]], [[2, 0, 0], [2, 2, 0], [0, 2, 0]]], float); K = [[0, 0, -1], [2, 2, 1]]
pruef(BT.geo_abstand(Q, Q.copy(), K) == 0.0, "geo_abstand gleicher Geometrie != 0")
g = BT.geo_abstand(Q, Q + [0, 0, 0.5], K, rand=0.0)
pruef(0.45 <= g <= 0.55, f"geo_abstand bei 0,5 m Versatz falsch: {g}")
pruef(BT.geo_abstand(Q, Q[:0], K) == float("inf"), "Geometrie nur auf einer Seite nicht als inf (fehlendes Bauteil = grosse Abweichung)")

# 5 Quelltext: keine Bauteil-Literale
WORTE = r"\b(dach|fenster|galerie|vordach|uhr|turm|durchfahrt|laufgang|bogen|gesims|traufe|nord|sued|ost|west|r\d\d)\b"
for f in (BT.zonen_urteil, BT.stl_zone, BT.in_zone, BT.geo_abstand, BT.zonen_auswerten, BT.zone_raster, BT.belegung, BT.hashbaum):
    src = "\n".join(z.split("#")[0] for z in inspect.getsource(f).splitlines() if not z.strip().startswith('"""'))
    src = re.sub(r'""".*?"""', "", src, flags=re.S)
    m = re.findall(WORTE, src.lower())
    pruef(not m, f"{f.__name__} enthaelt Einzelfall-Literale {m[:5]} - Zone muss aus Daten kommen")

# 6 Kurzkette
import kurzkette as KK
with tempfile.TemporaryDirectory() as td:
    base = os.path.join(td, "wurzel"); st = os.path.join(td, "stand")
    def lauf(n, commit, teil=False, stl=True):
        d = os.path.join(base, n); os.makedirs(os.path.join(d, "repo", "modelle", "stl"), exist_ok=True); os.makedirs(os.path.join(d, "bestenliste"), exist_ok=True)
        json.dump({}, open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
        json.dump(dict(commit=commit, stand=st, kette_rc=0, teilstand=dict(abbruch=dict(stufe="x", fehler="y")) if teil else None, rot=[]),
                  open(os.path.join(d, "kurzkette_ergebnis.json"), "w"))
        if stl: open(os.path.join(d, "repo", "modelle", "stl", "x_1-87.stl"), "wb").write(b"S" + n.encode())
        return d
    lauf("kurz_20261210_100000", "abc"); aus = os.path.join(base, "kurz_20261210_120000"); os.makedirs(aus)
    ctx = dict(ziel="x", aus=aus, stand=st, C0=dict(head="abc"))
    v, g_ = KK.gepaarter_vorlauf(ctx)
    pruef(v and v.endswith("kurz_20261210_100000/repo/modelle/stl/x_1-87.stl"), f"gepaarter Vorlauf (Vorfahr-Lauf mit STL) nicht gefunden: {v} ({g_})")
    lauf("kurz_20261210_110000", "abc", teil=True)
    v, g_ = KK.gepaarter_vorlauf(ctx)
    pruef(v is None and "TEILSTAND" in g_, f"abgebrochener Vorlauf (Teilstand) als Bezug genommen: {v} ({g_})")
    os.rename(os.path.join(base, "kurz_20261210_110000"), os.path.join(td, "weg")); lauf("kurz_20261210_110000", "abc", stl=False)
    v, g_ = KK.gepaarter_vorlauf(ctx)
    pruef(v is None and "STL fehlt" in g_, f"Vorlauf ohne STL nicht laut abgelehnt: {v} ({g_})")
    # bestenliste_pruefung: Zonen-ROT / Zonen-GRUEN mit geerbten
    R = os.path.join(td, "R"); os.makedirs(R)
    for fall, J, rc in (("rot", dict(rot=[dict(text="bestenliste@x1y1z1: ZONEN-TOR (a)")], rot_global=[{}, {}], zonen_tor=dict(aktiv=True, zeile="1 ROT", geerbt=[dict(text="g1")])), 5),
                        ("gruen", dict(rot=[], rot_global=[{}] * 16, zonen_tor=dict(aktiv=True, zeile="0 ROT", geerbt=[dict(text=f"g{i}") for i in range(16)],
                                                                    warnung_ausserhalb=[dict(text="bestenliste@x-7.5y9.3z20.3: ZONEN-TOR (b)")])), 0)):
        a2 = os.path.join(td, "aus_" + fall); os.makedirs(a2)
        cmds = []
        def lf(cmd, out, J=J, rc=rc):
            cmds.append(cmd); os.makedirs(out, exist_ok=True); json.dump(J, open(os.path.join(out, "bestenliste_tor.json"), "w")); return rc
        c2 = dict(ziel="x", repo=td, stand=st, aus=a2, R=R, stl=os.path.join(R, "x.stl"), env=dict(os.environ), vorlauf_gepaart="/v/x.stl")
        rot, info = KK.bestenliste_pruefung(c2, lauf_fn=lf)
        pruef("--vorlauf_gepaart" in cmds[0] and cmds[0][cmds[0].index("--vorlauf_gepaart") + 1] == "/v/x.stl", "Kurzkette reicht --vorlauf_gepaart nicht an das Tor")
        if fall == "rot": pruef(len(rot) == 1 and "ZONEN-TOR" in rot[0], f"Zonen-ROT nicht als ROT-Zeile 'ZONEN-TOR': {rot}")
        else: pruef(rot == [] and len(info["zonen_tor"]["geerbt"]) == 16 and info["zonen_tor"]["rot_global"] == 16,
                    f"gruenes Zonen-Urteil: Rot-Zeile oder geerbte Regionen verschwiegen: {rot}, {info.get('zonen_tor')}")
        if fall == "gruen": pruef(len(info["zonen_tor"].get("warnung_ausserhalb") or []) == 1, f"(b)-Warnung erreicht die Kurzkette nicht: {info['zonen_tor']}")
    c3 = dict(ziel="x", repo=td, stand=st, aus=os.path.join(td, "aus_aus"), R=R, stl=os.path.join(R, "x.stl"), env=dict(os.environ), vorlauf_gepaart="")
    cmds = []; KK.bestenliste_pruefung(c3, lauf_fn=lambda cmd, out: (cmds.append(cmd), 0)[1])
    pruef("--vorlauf_gepaart" not in cmds[0], "ohne gepaarten Vorlauf wird trotzdem --vorlauf_gepaart uebergeben")

# 7 Folgewerkzeuge lesen rot_global
import kette_urteil as KU
J = dict(rot=[], rot_global=[dict(kennung="k1", mitte=[0, 0, 0], laenge_m=20)], unter_schwelle=[], gedeckt=[])
pruef(len([r for r in KU._regionen(J) if r["_rot"]]) == 1, "kette_urteil liest mit Zonen-Tor das sperrende 'rot' statt 'rot_global' (Ampel springt)")
pruef('rot_global' in open(os.path.join(HIER, "methoden_messpruefer.py")).read(), "methoden_messpruefer misst 'rot' statt 'rot_global' (Zeitreihe bricht)")

print("GRUEN test_bestenliste_zonen" if not fehler else f"ROT test_bestenliste_zonen: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
