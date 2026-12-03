#!/usr/bin/env python3
"""test_bauteil_korrektur.py - synthetischer Test FOTO-KORREKTOR JE BAUTEIL (tools/bauteil_korrektur.py, 25.11.2026). CPU, ohne GPU, ohne Objektdaten.
Verwandt/Vorlaeufer: tools/test_param_suche.py (bekannte Wahrheit, echte Kameras + foto_diff - braucht ein Objekt und GPU), tools/test_zonen_kameras.py (Kamerawahl je Zone),
tools/test_tauschtest.py (Gegenprobe-Format).

Szene (Testgeometrie, keine Objektwerte): Wand y = 0, Bauteil davor = Kasten u -3..3, z_unten..z_oben, Ausladung w, dazu 'anzahl' Pfosten ueber dem Kasten.
Massliste im Format der Kette (fassaden[].o/d/n + gruppen[].u0/u1/z0/z1 + kanten_mass{...}). 14 Kameras 17-24 m vor der Wand (Azimut +-40 Grad), f 1200 px, 800 x 600.
'Fotos' = Kantenbild der WAHRHEIT (Kamera leicht verwackelt) + 30 Zufallslinien; Kosten = gekappte beidseitige Kantendistanz in fester Maske (wie foto_diff kosten_param).
Pruefungen:
  1. parameter_kandidaten: Familien, Unsicherheit aus sd_/p10_p90/ANNAHME, Pfostenliste 'nicht korrigierbar', Zone aus dem Pfad.
  2. VERSTELLT: z_unten gemessen 10,48 (Wahrheit 10,60, sd 0,08) -> angenommen, |Fund - 10,60| <= 0,05, Tauschtest gruen; Stueckzahl 2 (Wahrheit 3) -> 3.
  3. BESTAETIGT: Ausladung gemessen = Wahrheit -> keine Aenderung.
  4. RAUSCHEN: Fotos nur Zufallslinien -> keine Annahme.   5. VERTAUSCHTE POSEN (alle Fotos an falscher Kamera) -> keine Annahme.
  6. ROTE PROBE: dieselben Faelle 4/5 OHNE Halte-/Nulltor (nur Suchminimum) haetten mindestens einmal einen Wert geaendert - die Tore tragen.
  7. Fotowahl: zonen_kameras ohne Tor-Fotos, Suche/Halte disjunkt; tor_fotos liest bestand/neben_details/konvergenz/neben_fotos.
  8. Schattenbau: Generator baut in der Schattenkopie mit EINEM geaenderten Wert, Objektordner unberuehrt; wirkungsloser Wert erkannt.
  9. Uebernahme: Wert gesetzt, Sicherung + Liste 'foto_korrektur'; tauschtest.lies_block liest den Block; Stufe im Register.
Exit 0 = bestanden, 1 = Fehler."""
import os, sys, json, copy, subprocess
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ.setdefault("OMP_NUM_THREADS", "4")
import numpy as np, cv2
import bauteil_korrektur as BK, tauschtest as TT
from pfade import temp_ordner

F = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text, flush=True)
    if not ok: F.append(text)

W_, H_, FP = 800, 600, 1200.0
WAHR = dict(z_unten=10.60, z_oben=12.0, ausladung=1.2, anzahl=3)


def massliste(z_unten=10.48, ausladung=1.2, anzahl=2):
    return {"quelle": "test", "fassaden": [{"id": "f00", "o": [0.0, 0.0], "d": [1.0, 0.0], "n": [0.0, -1.0], "w_wand": 0.0,
            "gruppen": [{"u0": -3.5, "u1": 3.5, "z0": 9.5, "z1": 14.5, "kanten_mass": {
                "ausladung": ausladung, "ausladung_p10_p90": [ausladung - 0.13, ausladung + 0.13], "punkte_front": 4000,
                "kasten": {"z_unten": z_unten, "sd_z_unten": 0.08, "z_oben": 12.0, "u0": -3.0, "u1": 3.0},
                "pfosten_reihe": {"anzahl": anzahl}, "pfosten": [{"u": -2.0}, {"u": 2.0}],
                "tauschtest": {"ausladung": {"toleranz": 0.05}}}}]}]}


def segmente(J):
    g = J["fassaden"][0]["gruppen"][0]["kanten_mass"]; k = g["kasten"]; u0, u1, zu, zo, w = k["u0"], k["u1"], k["z_unten"], k["z_oben"], g["ausladung"]
    P = lambda u, z, ww: np.array([u, -ww, z])
    S = [(P(u0, zu, w), P(u1, zu, w)), (P(u0, zo, w), P(u1, zo, w)), (P(u0, zu, w), P(u0, zo, w)), (P(u1, zu, w), P(u1, zo, w)),
         (P(u0, zu, 0), P(u0, zu, w)), (P(u1, zu, 0), P(u1, zu, w)), (P(u0, zo, 0), P(u0, zo, w)), (P(u1, zo, 0), P(u1, zo, w)), (P(u0, zu, 0), P(u1, zu, 0))]
    n = int(g["pfosten_reihe"]["anzahl"]); L = u1 - u0
    for i in range(n):
        uc = u0 + (i + 0.5) * L / n
        for du in (-0.1, 0.1): S.append((P(uc + du, zo, w - 0.1), P(uc + du, zo + 2.0, w - 0.1)))
        S.append((P(uc - 0.1, zo + 2.0, w - 0.1), P(uc + 0.1, zo + 2.0, w - 0.1)))
    return S


def kameras(n=14, seed=1):
    rg = np.random.default_rng(seed); K = {}
    for i in range(n):
        az = np.radians(-40 + 80 * i / (n - 1)); r = rg.uniform(17, 24); C = np.array([r * np.sin(az), -r * np.cos(az), rg.uniform(4, 12)])
        ziel = np.array([0.0, -0.6, 11.5]); zc = (ziel - C) / np.linalg.norm(ziel - C); xc = np.cross(zc, [0, 0, 1.0]); xc /= np.linalg.norm(xc); yc = np.cross(zc, xc)
        R = np.array([xc, yc, zc]); K[f"foto{i:02d}.jpg"] = dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=FP, cx=W_ / 2, cy=H_ / 2, W=W_, H=H_)
    return K


def wackeln(k, rg):
    a = np.radians(rg.normal(0, 0.08, 3)); Rx = cv2.Rodrigues(a)[0]; R = Rx @ np.array(k["Rn"]); C = np.array(k["C"])
    return dict(k, Rn=R.tolist(), tn=(-R @ C).tolist())


def rendern(S, k):
    im = np.zeros((H_, W_), np.uint8); R = np.array(k["Rn"]); t = np.array(k["tn"])
    for a, b in S:
        pa, pb = R @ a + t, R @ b + t
        if pa[2] < 0.5 or pb[2] < 0.5: continue
        ua = (int(round(k["f"] * pa[0] / pa[2] + k["cx"])), int(round(k["f"] * pa[1] / pa[2] + k["cy"]))); ub = (int(round(k["f"] * pb[0] / pb[2] + k["cx"])), int(round(k["f"] * pb[1] / pb[2] + k["cy"])))
        cv2.line(im, ua, ub, 255, 1)
    return im > 0


def kosten(mod, foto, M, kap=8.0):
    mk, fk = mod & M, foto & M
    if mk.sum() < 20 or fk.sum() < 20: return None
    dF = np.minimum(cv2.distanceTransform((~fk).astype(np.uint8), cv2.DIST_L2, 5), kap); dM = np.minimum(cv2.distanceTransform((~mk).astype(np.uint8), cv2.DIST_L2, 5), kap)
    return float((dF[mk].mean() + dM[fk].mean()) / kap)


class Synth:
    """Kostenquelle wie FotoDiffKosten, aber Kanten-Render statt Generator + foto_diff."""
    def __init__(self, K, modus="wahr", seed=7):
        self.K = {BK._nr(f): k for f, k in K.items()}; self.J0 = None; rg = np.random.default_rng(seed); Sw = segmente(massliste(WAHR["z_unten"], WAHR["ausladung"], WAHR["anzahl"]))
        nrs = sorted(self.K); self.foto = {}
        for nr in nrs:
            im = rendern(Sw, wackeln(self.K[nr], rg)) if modus != "rauschen" else np.zeros((H_, W_), bool)
            st = np.zeros((H_, W_), np.uint8)
            for _ in range(30): cv2.line(st, tuple(int(x) for x in rg.integers(0, [W_, H_])), tuple(int(x) for x in rg.integers(0, [W_, H_])), 255, 1)
            self.foto[nr] = im | (st > 0)
        self.global_tausch = BK.null_paare(nrs) if modus == "vertauscht" else {}
    def parameter(self, p, J): self.p = p; self.J0 = J; self.masken = {}
    def _seg(self, w):
        J = copy.deepcopy(self.J0); BK.pfad_setzen(J, self.p["pfad"], w); return segmente(J)
    def wirkung(self, lo, hi, m): return any(sorted(map(lambda s: tuple(np.r_[s[0], s[1]]), self._seg(x))) != sorted(map(lambda s: tuple(np.r_[s[0], s[1]]), self._seg(m))) for x in (lo, hi))
    def bereit(self, lo, hi, fotos):
        for nr in fotos: self.masken[nr] = cv2.dilate(np.maximum(rendern(self._seg(lo), self.K[nr]), rendern(self._seg(hi), self.K[nr])).astype(np.uint8), np.ones((41, 41), np.uint8)) > 0
    def null_paare(self, fotos): return BK.null_paare(fotos)
    def kosten(self, werte, fotos, tausch=None):
        out = {}
        for w in werte:
            S = self._seg(w); out[w] = {}
            for nr in fotos:
                bild = self.foto[(tausch or {}).get(nr, self.global_tausch.get(nr, nr))]
                c = kosten(rendern(S, self.K[nr]), bild, self.masken[nr])
                if c is not None: out[w][nr] = c
        return out


def lauf(J, pfad, modus, seed=7, ohne_tore=False):
    P, _ = BK.parameter_kandidaten(J, "audit/test_auto.json"); p = next(x for x in P if x["pfad"] == pfad)
    K = kameras(); B = Synth(K, modus, seed); B.parameter(p, J)
    nrs = sorted(BK._nr(f) for f in K); suche, halte = nrs[0::2], nrs[1::2]
    if ohne_tore:
        wf, st, ks, _, _ = BK.raster(p); W = {k: wf(k) for k in ks if wf(k) is not None}; B.bereit(W[min(W)], W[max(W)], suche); Kk = B.kosten(sorted(set(W.values())), suche)
        v, z, _ = BK.bestes(W, Kk, ks, p["familie"] == "stueckzahl")
        return dict(vorschlag=v, zustand=z, geaendert=v is not None and z == "ok" and abs(v - p["wert"]) >= st / 2.0)
    return BK.korrigiere(p, B, suche, halte)


def main():
    # 1. Parameter
    J = massliste(); P, nicht = BK.parameter_kandidaten(J, "audit/test_auto.json"); D = {p["pfad"]: p for p in P}
    zu = "fassaden/0/gruppen/0/kanten_mass/kasten/z_unten"; au = "fassaden/0/gruppen/0/kanten_mass/ausladung"; an = "fassaden/0/gruppen/0/kanten_mass/pfosten_reihe/anzahl"
    pruef(zu in D and D[zu]["familie"] == "hoehenlage" and abs(D[zu]["sigma"] - 0.08) < 1e-9 and "sd_z_unten" in D[zu]["sigma_quelle"], f"1. z_unten: Hoehenlage, sigma 0,08 aus sd_z_unten ({D.get(zu, {}).get('sigma_quelle')})")
    pruef(au in D and abs(D[au]["sigma"] - 0.26 / 2.563) < 1e-6, f"1. Ausladung: sigma aus p10_p90 ({D.get(au, {}).get('sigma')})")
    pruef(an in D and D[an]["familie"] == "stueckzahl", "1. anzahl = Stueckzahl (diskret)")
    pruef(any("pfosten" in x["pfad"] and "Liste" in x["grund"] for x in nicht), "1. Pfostenliste (Lage je Eintrag) als Stueckzahl NICHT korrigierbar gemeldet")
    pruef(D[zu]["zone"]["zone"] == [-3.5, 3.5, 9.5, 14.5] and not any(p["pfad"].endswith("gruppen/0/u0") for p in P), "1. Zone aus u0/u1/z0/z1 der Gruppe, Zonenkasten selbst kein Parameter")
    pruef(not any("tauschtest" in p["pfad"] or "punkte_front" in p["pfad"] for p in P), "1. Statistik-/Tauschtestfelder keine Parameter")
    # 1b. Uhr als Vektor-Koerper (04.12.: Generator baut aus vektor.ra/ri, d_aussen schneidet nur die Scheibe -> Rueckrechnung d_aussen "unmessbar"):
    #     Radien ra/ri sind Querschnitt-Parameter (Schwabentor uhren_auto f00/uhren/0/vektor/ra)
    U = {"f00": {"o": [0, 0], "d": [1, 0], "n": [0, 1], "uhren": [{"u0": -2.6, "u1": 2.6, "z0": 29.7, "z1": 34.8, "u": 0.1, "z": 32.3, "d_aussen": 5.05,
                                                                    "vektor": {"ra": 2.52, "ri": 1.59}}]}}
    PU = {p["pfad"]: p for p in BK.parameter_kandidaten(U, "audit/uhren_auto.json")[0]}
    pruef(PU.get("f00/uhren/0/vektor/ra", {}).get("familie") == "querschnitt" and PU.get("f00/uhren/0/vektor/ri", {}).get("familie") == "querschnitt",
          f"1b. Uhr vektor/ra + vektor/ri = Querschnitt-Parameter ({sorted(PU)})")
    # 2. verstellt
    e = lauf(J, zu, "wahr")
    pruef(e["angenommen"] and abs(e["wert_nachher"] - WAHR["z_unten"]) <= 0.05 and e["tauschtest"]["status"] == "gruen",
          f"2. z_unten 10,48 -> {e['wert_nachher']} (Wahrheit 10,60; {e.get('grund')}; Tauschtest {e.get('tauschtest', {}).get('status')})")
    pruef(e["quelle"] == "foto-fit" and e["wert_vorher"] == 10.48 and set(e["fotos_suche"]).isdisjoint(e["fotos_halte"]) and e["halte"]["n"] >= 4 and e["nullkontrolle"]["n"] >= 4,
          "2. Massprotokoll: quelle foto-fit, vorher/nachher, Suche/Halte disjunkt, Halte + Nullkontrolle gerechnet")
    e2 = lauf(J, an, "wahr")
    pruef(e2["angenommen"] and e2["wert_nachher"] == 3, f"2. Stueckzahl 2 -> {e2['wert_nachher']} (Wahrheit 3; {e2.get('grund')})")
    # 3. bestaetigt
    e3 = lauf(J, au, "wahr")
    pruef(not e3["angenommen"] and e3["wert_nachher"] == 1.2, f"3. Ausladung = Wahrheit -> bleibt ({e3.get('grund')})")
    # 4./5. Rauschen, vertauschte Posen
    for modus in ("rauschen", "vertauscht"):
        for pf in (zu, an):
            r = [lauf(J, pf, modus, seed=s) for s in (7, 8, 9)]
            pruef(not any(x["angenommen"] for x in r), f"{4 if modus == 'rauschen' else 5}. {modus} {pf.split('/')[-1]}: keine Annahme ({'; '.join(str(x.get('grund'))[:70] for x in r)})")
    # 6. rote Probe: nur Suchminimum (ohne Halte/Null/Tausch) aendert in Rauschen/Vertauscht mindestens einmal den Wert
    roh = [lauf(J, pf, modus, seed=s, ohne_tore=True)["geaendert"] for modus in ("rauschen", "vertauscht") for pf in (zu, an) for s in (7, 8, 9)]
    pruef(any(roh), f"6. ROTE PROBE: ohne Halte-/Nulltor haette das Suchminimum (innen, konvex) {sum(roh)} von {len(roh)} Rausch-/Tauschfaellen geaendert")
    gut = dict(n=8, gewinn=0.10, se=0.01, anteil=1.0)
    pruef(BK.urteil(gut, dict(n=8, gewinn=0.0, se=0.01, anteil=0.5), "gruen", "ok", 0.2, 0.08)[0], "6. urteil: Halte-Gewinn 10 SE, Null 0 -> Annahme")
    pruef(not BK.urteil(gut, dict(n=8, gewinn=0.09, se=0.01, anteil=1.0), "gruen", "ok", 0.2, 0.08)[0], "6. urteil: Nullkontrolle mit gleichem Gewinn -> KEINE Annahme")
    pruef(not BK.urteil(gut, None, "gruen", "ok", 0.2, 0.08)[0] and not BK.urteil(gut, dict(n=8, gewinn=0.0, se=0.01, anteil=0.5), "rot", "ok", 0.2, 0.08)[0],
          "6. urteil: ohne Nullkontrolle bzw. Tauschtest rot -> KEINE Annahme")
    pruef(not BK.urteil(dict(n=8, gewinn=0.02, se=0.01, anteil=1.0), dict(n=8, gewinn=0.0, se=0.001, anteil=0.5), "gruen", "ok", 0.2, 0.08)[0], "6. urteil: Halte-Gewinn 2 SE -> KEINE Annahme (Rauschen)")
    # 7. Fotowahl je Zone ohne Tor-Fotos
    td = temp_ordner("test_bauteil_korrektur_"); od = os.path.join(td, "modelle", "x"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(od, "bestand"))
    json.dump({"zonen": {"vorbau_f00": {"fotos": ["foto03", "foto04"], "f1": {"foto05": 0.5}}}}, open(os.path.join(od, "bestand", "bestand.json"), "w"))
    json.dump({"bauteile": [{"ansichten": [{"foto": "foto06"}]}]}, open(os.path.join(od, "audit", "neben_details.json"), "w"))
    json.dump({"seiten": {"+x": {"fotos": ["foto07.jpg"]}}}, open(os.path.join(od, "audit", "konvergenz_fotosatz.json"), "w"))
    gs = BK.tor_fotos(od, {"neben_fotos": ["foto08"]})
    pruef(gs == {"foto03", "foto04", "foto05", "foto06", "foto07", "foto08"}, f"7. Tor-Fotos aus bestand/neben_details/konvergenz/neben_fotos ({sorted(gs)})")
    s, h, info = BK.fotos_fuer_zone(kameras(), D[zu]["zone"], gs, n=16)
    pruef(not (set(s) | set(h)) & gs and set(s).isdisjoint(h) and len(s) >= 3 and len(h) >= 3, f"7. Zonenfotos ohne Tor-Fotos, Suche {len(s)} / Halte {len(h)} disjunkt ({info.get('gesperrt_tor')} gesperrt)")
    # 8. Schattenbau mit Mini-Generator
    R = os.path.join(td, "wurzel"); o2 = os.path.join(R, "modelle", "x"); os.makedirs(os.path.join(o2, "audit")); os.makedirs(os.path.join(o2, "sfm")); os.makedirs(os.path.join(R, "tools"))
    json.dump(massliste(), open(os.path.join(o2, "audit", "test_auto.json"), "w")); open(os.path.join(o2, "sfm", "gross.bin"), "w").write("x")
    open(os.path.join(R, "modelle", "x_gen.py"), "w").write(
        "import os, json\nHERE = os.path.dirname(os.path.abspath(__file__))\nJ = json.load(open(os.path.join(HERE, 'x', 'audit', 'test_auto.json')))\n"
        "k = J['fassaden'][0]['gruppen'][0]['kanten_mass']\nos.makedirs(os.path.join(HERE, 'stl'), exist_ok=True)\n"
        "open(os.path.join(HERE, 'stl', 'x_1-87.stl'), 'w').write('z %.4f a %.4f' % (k['kasten']['z_unten'], k['ausladung']))\n"
        "json.dump([], open(os.path.join(HERE, 'x', 'elemente.json'), 'w'))\nopen(os.path.join(HERE, 'x', 'audit', 'fenster_bau.json'), 'w').write('{}')\n")
    json.dump({"generator": f"{sys.executable} modelle/x_gen.py", "fotos_dir": "fotos"}, open(os.path.join(o2, "objekt.json"), "w"))
    vor = {f: os.path.getmtime(os.path.join(w, f)) for w, _, fs in os.walk(o2) for f in fs}
    try:
        FB = BK.FotoDiffKosten(os.path.join(o2, "objekt.json"), os.path.join(td, "aus"), n_bau=2, root=R)
        p = dict(datei="audit/test_auto.json", pfad=zu, zone=D[zu]["zone"], bauteil="fassaden/0/gruppen/0/kanten_mass/kasten"); FB.parameter(p)
        ok_w = FB.wirkung(10.40, 10.56, 10.48); txt = open(FB.stl[10.56]).read()
        p2 = dict(p, pfad="fassaden/0/gruppen/0/kanten_mass/punkte_front"); FB.parameter(p2); ok_l = not FB.wirkung(3900, 4100, 4000)
        nach = {f: os.path.getmtime(os.path.join(w, f)) for w, _, fs in os.walk(o2) for f in fs}
        pruef(ok_w and txt.startswith("z 10.5600") and ok_l, f"8. Schattenbau: Probewert im STL ({txt}), wirkungsloser Wert erkannt ({ok_l})")
        pruef(vor == nach and os.path.islink(os.path.join(FB.slots[0], "modelle", "x", "sfm")) and not os.path.islink(os.path.join(FB.slots[0], "modelle", "x", "audit")),
              "8. Objektordner unberuehrt (elemente.json/fenster_bau.json nur im Schatten), audit kopiert, sfm verlinkt")
    except SystemExit as ex: pruef(False, f"8. Schattenbau: {ex}")
    # 9. Uebernahme + Tauschtest-Block
    e_ = dict(e, datei="audit/test_auto.json"); n = BK.uebernehmen(o2, [e_])
    J2 = json.load(open(os.path.join(o2, "audit", "test_auto.json")))
    pruef(n == 1 and BK.pfad_holen(J2, zu) == e["wert_nachher"] and J2["foto_korrektur"][0]["quelle"] == "foto-fit" and os.path.exists(os.path.join(o2, "audit", "test_auto.json.vor_bauteil_korrektur")),
          "9. Uebernahme: Wert gesetzt, Liste foto_korrektur, Sicherung .vor_bauteil_korrektur")
    st = next((x for x in TT.MESS_STUFEN if x["stufe"] == BK.STUFE), None)
    blk = TT.lies_block({"tauschtest": {f"{e_['datei']}:{zu}": e["tauschtest"]}}, dict(stufe=BK.STUFE))
    pruef(st is not None and st["leser"] == "lies_block" and st["datei"] == "audit/bauteil_korrektur.json" and blk and blk[0]["status"] == "gruen",
          "9. tauschtest.MESS_STUFEN 'bauteil_korrektur' (lies_block) liest den Block gruen")
    print("TEST bauteil_korrektur:", "BESTANDEN" if not F else f"{len(F)} FEHLER"); return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
