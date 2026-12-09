#!/usr/bin/env python3
"""test_durchfahrt_waende.py - INNENWAENDE DER TORDURCHFAHRT AUS FOTOS statt 'Innenwand = Stirnkante' (G5, 09.12.2026). Ohne Dateien, < 60 s, ohne GPU.

Anlass: Abweichungsfinder Lauf kurz_20261209_213122, Bauteil feinrelief_z0-100, Seite Innen: Flecken #6 (S 1,68, Rang 6), #35, #36, #38, #47 'fehlt_kante'
an beiden Innenwaenden des Torwegs (y 12,94 Ost / y 17,5 West). Foto 113456 (im Torweg, Blick Sued): hinter dem Stirnpfeiler mit Kaempfer springt die
verputzte Innenwand zurueck, Sockelband und Pfeilerecke liegen weit neben den roten Modellkanten; commons_orig2__190/009: dieselbe Pfeilerecke von aussen.
Ursache (Klasse): tools/durchfahrt_innen_fotos.eintragen setzte u_links/u_rechts = Stirnkante ('ANNAHME: Innenwaende = Stirnkante (Laibungen nicht eigens
gemessen)') - die Innenwaende einer Durchfahrt wurden NIE gemessen, nur die Decke (waagrechter Sweep). Jede Durchfahrt mit Wandvorlage/Pfeiler an der Stirn
wird dadurch zu schmal und ohne Pfeilerkante gebaut. Gegenprobe Wolke (nur Gegenprobe): Ost 12,55-12,9, West 17,9-18,1 gegen Modell 12,90-13,33 / 17,27-17,72.
Fix: senkrechter Ebenen-Sweep je Innenwand (laibung_sweep + laibung_urteil: Ruecksprung / buendig / kein Urteil, Pfeilertiefe nur mit gemessener Wand davor),
waende_eintragen (Messung als Weltlinie, Gegenseite rechnet in ihren Rahmen um, je Wand die Messung mit den meisten Zellen, Fotos uneinig -> ANNAHME bleibt).
 1. Synthetik (Torweg mit Pfeiler + Ruecksprung, 6 Kameras im Torweg, gerenderte Textur): Ruecksprung 0,5 m / Pfeiler 2,0 m je Seite gemessen (+- 0,15 / 0,4).
 2. Varianten in EINEM Test: Ruecksprung 0,3 und 0,8 m, Pfeiler 1,0 und 3,0 m.
 3. NULLKONTROLLE: Torweg ohne Ruecksprung (Waende = Stirnkante) -> 'buendig', eintragen laesst u_links/u_rechts unveraendert.
 4. Echte Eingaben (Schwabentor oeffnungen_auto.json f00/f01 + Wandmessung des Laufs, Weltlinien): (a) wie gemessen - Ost-Pfeiler nur Nord, West-Pfeiler nur
    Sued - nichts gebaut, ANNAHME + Fotoauftrag (Gegenlauf mit uebertragener Pfeilertiefe erzeugte Finder-Fleck S 0,82 an der ungemessenen West-Pfeilerecke Nord);
    (b) mit Pfeiler an beiden Enden: beide Seiten aus der Messung, Stirntiefe Sued 1,25, Generator oeffnet den Ruecksprung, der Stirnpfeiler bleibt Mauer.
 5. Fotos uneinig (zwei Messungen derselben Wand 0,6 m auseinander) -> Seite bleibt Stirnkante mit ANNAHME, Fotoauftrag.
 6. Quelltext: laibung_sweep/laibung_urteil/waende_eintragen ohne Einzelwerte des Schwabentors (keine Koordinaten-Literale).
Verwandt: tools/test_torweg_dicke.py (Generator-Teil), tools/durchfahrt_innen_fotos.py, bauteile.oeffnungen_aus_json."""
import sys, os, re, json, copy, inspect, tempfile, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI, gestalt_quelle as GQ

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

HAT = all(hasattr(DI, f) for f in ("laibung_sweep", "laibung_urteil", "waende_eintragen"))
pruef(HAT, "durchfahrt_innen_fotos hat laibung_sweep / laibung_urteil / waende_eintragen (Innenwaende werden gemessen)")

# ---------------------------------------------------------------- Synthetik
HB, DICKE, HC = 2.0, 8.0, 5.0
X = dict(u=0.0, breite=2 * HB, kaempfer=3.5, scheitel=5.0, form="spitz", unten=0.0, wand_tiefe_m=0.0)
O, D, N = np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([1.0, 0.0])          # Fassade x = 0, Torweg nach -x, u = y

def textur(a, b):
    v = 128.0
    for k, (fa, fb, ph, am) in enumerate(((3.1, 1.7, 0.0, 25), (7.3, -2.9, 1.0, 20), (23.0, 17.0, 2.0, 18), (61.0, -37.0, 0.5, 16), (97.0, 71.0, 1.7, 14), (143.0, -113.0, 2.9, 12))):
        v = v + am * np.sin(fa * a + fb * b + ph)
    return v

def rendern(C, R, f, W, H, delta, pfeiler):
    yy, xx = np.mgrid[0:H, 0:W].astype(float); r = np.stack([(xx - W / 2) / f, (yy - H / 2) / f, np.ones_like(xx)], -1) @ R; r = r.reshape(-1, 3)
    best = np.full(len(r), np.inf); val = np.full(len(r), 128.0)
    def ebene(achse, wert, grenzen, uv):
        with np.errstate(divide="ignore", invalid="ignore"): lam = (wert - C[achse]) / r[:, achse]
        P = C[None, :] + lam[:, None] * r; ok = (lam > 0.05) & (lam < best)
        for ax, lo, hi in grenzen: ok &= (P[:, ax] >= lo) & (P[:, ax] <= hi)
        best[ok] = lam[ok]; val[ok] = textur(P[ok, uv[0]], P[ok, uv[1]] + 3.7 * achse + 0.9 * wert)
    yo = HB + delta
    for s in (-1, 1):
        ebene(1, s * HB, [(0, -pfeiler, 0.0), (2, 0, HC)], (0, 2))
        ebene(1, s * yo, [(0, -DICKE, -pfeiler), (2, 0, HC)], (0, 2))
        if delta > 0: ebene(0, -pfeiler, [(1, min(s * HB, s * yo), max(s * HB, s * yo)), (2, 0, HC)], (1, 2))
    ebene(2, 0.0, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1)); ebene(2, HC, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1))
    ebene(0, -DICKE, [(1, -yo, yo), (2, 0, HC)], (1, 2))
    for s in (-1, 1): ebene(0, 0.0, [(1, min(s * HB, s * 9.0), max(s * HB, s * 9.0)), (2, 0, 12.0)], (1, 2))       # Fassade neben der Oeffnung
    ebene(0, 0.0, [(1, -HB, HB), (2, X["kaempfer"] + 1.2, 12.0)], (1, 2))                                          # Fassade ueber der Oeffnung (grob)
    ebene(2, 0.0, [(0, 0.0, 9.0), (1, -9.0, 9.0)], (0, 1))                                                         # Strasse vor der Stirn
    return val.reshape(H, W).astype(np.float32)

def kamera(C, yaw_deg, pitch_deg=-5.0):
    fw = np.array([np.cos(np.radians(yaw_deg)) * np.cos(np.radians(pitch_deg)), np.sin(np.radians(yaw_deg)) * np.cos(np.radians(pitch_deg)), np.sin(np.radians(pitch_deg))])
    re_ = np.cross(fw, [0, 0, 1.0]); re_ /= np.linalg.norm(re_); dn = np.cross(fw, re_)
    return np.stack([re_, dn, fw])                                                    # Zeilen: Kamera-x (rechts), -y (unten), z (vorn) in Welt

def szene(delta, pfeiler):
    W, H, f = 640, 480, 420.0; fotos = []; namen = []
    standorte = [((4.0, -0.8, 1.6), 180 + 6), ((5.0, 0.9, 1.5), 180 - 6), ((3.0, 0.1, 1.7), 180 + 2), ((-1.3, -0.3, 1.6), 180 - 10),
                 ((-0.7, 0.5, 1.4), 180 + 30), ((-1.1, -0.9, 1.8), 180 - 30)]                    # 3 vor der Stirn (wie Strassenfotos), 3 im Torweg
    for i, (C, yaw) in enumerate(standorte):
        C = np.array(C); R = kamera(C, yaw); g = rendern(C, R, f, W, H, delta, pfeiler)
        rv, _ = cv2.Rodrigues(R); K = dict(rvec=rv.ravel().tolist(), t=(-R @ C).tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H])
        fotos.append((K, g, 1.0)); namen.append(f"syn{i}")
    return fotos, namen

def messen_syn(delta, pfeiler):
    fotos, namen = szene(delta, pfeiler)
    return {s: DI.laibung_urteil(DI.laibung_sweep(fotos, O, D, N, X, 0.0, DICKE, s, namen), DICKE) for s in (-1, 1)}

if HAT:
    for delta, pf in ((0.5, 2.0), (0.3, 1.0), (0.8, 3.0)):
        U = messen_syn(delta, pf)
        for s, u in U.items():
            okw = u.get("ok") and u.get("art") == "ruecksprung" and abs(u["wand"] - delta) <= 0.15
            # Pfeilertiefe = obere Schranke (die Wand direkt hinter dem Pfeiler ist aus den meisten Standorten verdeckt): nie zu flach (sonst schnitte der Kasten
            # in den echten Pfeiler), hoechstens 1 m zu tief; ohne Wandbeleg vor dem Ruecksprung None (ehrlich unbekannt)
            pv = u.get("pfeiler_vorn"); okp = pv is None or (pf <= pv + 0.2 and pv - pf <= 1.0)
            pruef(okw and okp, f"Synthetik Ruecksprung {delta} m / Pfeiler {pf} m, Seite {s:+d}: gemessen {u.get('art') or u.get('grund')} "
                               f"{u.get('wand')} m, Pfeiler {pv} m (Schranke unten {u.get('pfeiler_vorn_min')})")
        pruef(any(u.get("pfeiler_vorn") is not None for u in U.values()), f"Synthetik Pfeiler {pf} m: mindestens eine Seite misst die Pfeilertiefe")
    U0 = messen_syn(0.0, 0.0)
    for s, u in U0.items():
        pruef(u.get("ok") and u.get("art") == "buendig", f"NULLKONTROLLE ohne Ruecksprung, Seite {s:+d}: {u.get('art') or u.get('grund')} (soll buendig)")
    x0 = copy.deepcopy(X); x0.update(durchfahrt=True, gebaut=True, dicke_m=DICKE)
    B0 = dict(ok=True, art="flach", decke=4.9, stirn_vorn=0.5, gestalt_quelle=GQ.messung("durchfahrt_innen_fotos", ["a", "b", "c"], decke=4.9),
              waende={("links" if s < 0 else "rechts"): dict(u, **({"punkt": (O + s * (HB + u["wand"]) * D).tolist(), "richtung": (-N).tolist(), "zellen": 50} if u.get("ok") else {}))
                      for s, u in U0.items()})
    DI.eintragen(x0, B0, None, oe={"f00": dict(o=O.tolist(), d=D.tolist(), n=N.tolist(), oeffnungen=[x0])}, fid="f00")
    pruef(abs(x0["innen"]["u_links"] + HB) < 1e-6 and abs(x0["innen"]["u_rechts"] - HB) < 1e-6,
          f"NULLKONTROLLE eintragen: u {x0['innen']['u_links']}/{x0['innen']['u_rechts']} = Stirnkante -{HB}/+{HB}")

# ---------------------------------------------------------------- echte Eingaben Schwabentor (oeffnungen_auto.json Lauf kurz_20261209_213122, gekuerzt)
def fas(o, d, n, x): return dict(o=o, d=d, n=n, fotos=["a"], oeffnungen=[x])
X0 = dict(art="bogen", gebaut=True, durchfahrt=True, gegen="f01", form="spitz", u=0.238, breite=4.398, kaempfer=3.813, scheitel=6.652, unten=-0.028, wand_tiefe_m=-0.35,
          dicke_m=11.684, tiefe_m=5.892, annahmen=[])
X1 = dict(art="bogen", gebaut=True, durchfahrt=True, gegen="f00", form="spitz", u=-0.181, breite=4.367, kaempfer=3.997, scheitel=6.284, unten=-0.028, wand_tiefe_m=-0.25,
          dicke_m=11.683, tiefe_m=5.892, annahmen=[])
E = {"f00": fas([3.736338765143183, 15.285188595694338], [-0.029655713502864632, 0.999560172604249], [0.999560172604249, 0.029655713502864632], X0),
     "f01": fas([-7.9413026159985, 14.903203890713131], [0.043685, -0.999045], [-0.999045362266701, -0.04368482726755523], X1)}
def wand(F, x, s, delta, zellen, pv=None, ph=None):
    o, d, n = (np.array(F[k], float) for k in ("o", "d", "n"))
    return dict(ok=True, art="ruecksprung", wand=delta, zellen=zellen, pfeiler_vorn=pv, pfeiler_hinten=ph,
                punkt=(o + (x["u"] + s * (x["breite"] / 2 + delta)) * d).tolist(), richtung=(-n).tolist(), gestalt_quelle=GQ.messung("durchfahrt_innen_fotos", ["a", "b", "c"], wand=delta))
# Messung des Laufs (tools/durchfahrt_innen_fotos.py mit laibung_sweep auf den echten 26 + 14 Fotos, 09.12.2026)
GQd = GQ.messung("durchfahrt_innen_fotos", ["k1", "k2", "k3"], art_innen="flach", decke=7.313, stirn_vorn=0.75)
B00 = dict(ok=True, art="flach", decke=7.313, stirn_vorn=0.75, gestalt_quelle=GQd,
           waende=dict(links=wand(E["f00"], X0, -1, 0.55, 200, pv=0.75), rechts=wand(E["f00"], X0, 1, 0.65, 288)))
B01 = dict(ok=False, grund="nur 19 sichere Zellen (< 40)", waende=dict(links=wand(E["f01"], X1, -1, 0.55, 267, pv=1.25), rechts=dict(ok=False, grund="0 Zellen")))
def alle_eintragen(Ba, Bb):
    E_ = copy.deepcopy(E); xa, xb = E_["f00"]["oeffnungen"][0], E_["f01"]["oeffnungen"][0]
    DI.eintragen(xa, copy.deepcopy(Ba), copy.deepcopy(Bb), oe=E_, fid="f00"); DI.eintragen(xb, copy.deepcopy(Bb), copy.deepcopy(Ba), oe=E_, fid="f01")
    return E_, xa["innen"], xb["innen"]
sk0 = (X0["u"] - X0["breite"] / 2, X0["u"] + X0["breite"] / 2); sk1 = (X1["u"] - X1["breite"] / 2, X1["u"] + X1["breite"] / 2)
# 4a ECHT wie gemessen: Ost-Pfeiler nur Nord (0,75), West-Pfeiler nur Sued (1,25) gemessen -> KEINE Wand gebaut (ungemessenes Pfeilerende), ANNAHME + Fotoauftrag
E2e, I0, I1 = alle_eintragen(B00, B01)
pruef(abs(I0["u_links"] - sk0[0]) < 2e-3 and abs(I0["u_rechts"] - sk0[1]) < 2e-3 and abs(I1["u_links"] - sk1[0]) < 2e-3 and abs(I1["u_rechts"] - sk1[1]) < 2e-3,
      f"echt wie gemessen: Ruecksprung ohne Pfeilertiefe an beiden Enden -> Stirnkante bleibt (f00 {I0['u_links']}/{I0['u_rechts']}, f01 {I1['u_links']}/{I1['u_rechts']})")
pruef(sum("NICHT gemessen - nicht gebaut" in a for a in I0["annahmen"]) == 2 and "Pfeilertiefe" in (I0.get("fotoauftrag_waende") or ""),
      f"echt wie gemessen: ANNAHME je Wand 'Pfeilertiefe ... NICHT gemessen' + Fotoauftrag ({(I0.get('fotoauftrag_waende') or '')[:120]})")
# 4b ECHT mit Pfeiler an beiden Enden (Ost Sued 1,25 / West Nord 0,75 ergaenzt): Waende gebaut, Stirntiefe Sued 1,25
B00b = copy.deepcopy(B00); B00b["waende"]["links"]["pfeiler_hinten"] = 1.25; B00b["waende"]["rechts"]["pfeiler_vorn"] = 0.75
E2, I0, I1 = alle_eintragen(B00b, B01)
pruef(I0["u_links"] < sk0[0] - 0.3 and I0["u_rechts"] > sk0[1] + 0.3, f"echt+Pfeiler f00: Innenwaende u {I0['u_links']}/{I0['u_rechts']} hinter der Stirnkante {sk0[0]:.3f}/{sk0[1]:.3f}")
pruef(I1["u_links"] < sk1[0] - 0.3 and I1["u_rechts"] > sk1[1] + 0.3, f"echt+Pfeiler f01: Innenwaende u {I1['u_links']}/{I1['u_rechts']} hinter der Stirnkante {sk1[0]:.3f}/{sk1[1]:.3f} (Ost von f00 umgerechnet)")
pruef(abs(I1["stirn_vorn"] - 1.25) < 1e-6 and abs(I0["stirn_hinten"] - 1.25) < 1e-6, f"echt+Pfeiler: Stirntiefe Sued {I1['stirn_vorn']} (f01 vorn) / {I0['stirn_hinten']} (f00 hinten) = Wandmessung 1,25")
pruef(not any("Innenwaende = Stirnkante" in a for a in I0["annahmen"] + I1["annahmen"]), "echt+Pfeiler: ANNAHME 'Innenwaende = Stirnkante' entfaellt (beide Seiten gemessen)")
try:
    import bauteile as BT, pfade
    from manifold3d import Manifold as M
    def bauen(auto):
        turm = M.cube((11.68, 12.5, 20.0)).translate((-7.94, 9.0, 0.0)); GQ.zuruecksetzen()
        with tempfile.TemporaryDirectory(dir=pfade.temp_ordner()) as td:
            a_ = os.path.join(td, "audit"); os.makedirs(a_); oj = os.path.join(a_, "oeffnungen_auto.json"); json.dump(auto, open(oj, "w"))
            k, bel, zm = BT.oeffnungen_aus_json(turm, oj)
        return k
    def voll(k, px, py, pz, a=0.06): return (k ^ M.cube((a, a, a)).translate((px - a / 2, py - a / 2, pz - a / 2))).volume() > 1e-7
    k = bauen(E2); kv = bauen(E)
    def yu(F, u, w): return (np.array(F["o"]) + u * np.array(F["d"]) - w * np.array(F["n"]))
    pm = yu(E["f00"], sk0[0] - 0.3, 5.0); ps = yu(E["f00"], sk0[0] - 0.3, 0.4)
    pruef(voll(kv, pm[0], pm[1], 2.0), f"vorher (Stirnkante): Punkt 0,3 m hinter der Ost-Stirnkante in Torwegmitte ({pm[0]:.2f}, {pm[1]:.2f}, 2) ist Mauer")
    pruef(not voll(k, pm[0], pm[1], 2.0), f"nachher: derselbe Punkt ist offen (Ruecksprung gebaut)")
    pruef(voll(k, ps[0], ps[1], 2.0), f"nachher: Stirnpfeiler (0,4 m tief, 0,3 m neben der Stirnkante) bleibt Mauer")
except ImportError as e:
    pruef(False, f"Generator-Teil nicht pruefbar: {e}")

# ---------------------------------------------------------------- uneinig
E3 = copy.deepcopy(E); x0 = E3["f00"]["oeffnungen"][0]; B01u = copy.deepcopy(B01); B01u["waende"]["links"] = wand(E["f01"], X1, -1, 1.25, 267, pv=1.25)
DI.eintragen(x0, copy.deepcopy(B00), B01u, oe=E3, fid="f00"); I = x0["innen"]
pruef(abs(I["u_rechts"] - sk0[1]) < 1e-6 and any("uneinig" in a for a in I["annahmen"]) and I.get("fotoauftrag_waende"),
      f"uneinig (West 0,65 gegen 1,25): u_rechts {I['u_rechts']} = Stirnkante {sk0[1]:.3f}, ANNAHME + Fotoauftrag")

# ---------------------------------------------------------------- Quelltext ohne Einzelwerte
if HAT:
    src = "".join(re.sub(r"#.*", "", inspect.getsource(getattr(DI, f))) for f in ("laibung_sweep", "laibung_urteil", "waende_eintragen", "_wand_kandidaten", "waende_messen"))
    src = re.sub(r'"""[\s\S]*?"""', "", src)
    lit = sorted(set(re.findall(r"(?<![\w.])\d+\.\d+", src)) - {"0.0", "0.3", "0.5", "0.6", "1.0", "1e-6", "0.05"})
    pruef(not lit and not re.search(r"f0\d|schwab", src, re.I), f"Quelltext ohne Einzelwerte/Namen (Literale ausser 0/0,05/0,3 Kamera-Mindestabstand wie decke_sweep/0,5/0,6/1: {lit})")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
