#!/usr/bin/env python3
"""test_laterne_aus_fotos.py - feste synthetische Tests fuer tools/laterne_aus_fotos.py und bauteile.laterne (22.11.2026). Ohne Dateien, Sekunden.

Anlass: Schwabentor-1120 - spitze_aus_umriss.py baute die Laterne als runde Zwiebel; querschnitt() kannte nur Quadrat gegen Kreis, ein Achteck schwankt in der
Silhouette nur um 8 % und 16 von 17 Fotos lagen in 25 Grad Blickrichtung. Jetzt Eckenzahl aus den Kanten IM INNEREN der Silhouette.
A) Offene Pfosten: Quadrat (n 4) und Achteck (n 8) aus Fotos in NUR 25 Grad Blickrichtung -> richtige Eckenzahl, Umkreis auf 5 cm (Achteck darf beim Quadrat nicht gewinnen).
B) Geschlossene facettierte Haube (Helligkeitsstufen je Facette, duenne Naehte als Stoerung): Achteck aus 8 Fotos ueber 60 Grad -> n 8; gespiegelte Bilder -> n 8 + 'gespiegelt'.
C) Formfamilie: Zwiebel / gerade Pyramide / geschweift; Zonen aus einem synthetischen Breitenprofil (Pfosten, Krempe, Taille, Bauch, Hals, Knauf).
D) bauteile.laterne: 4 offene Pfosten (Schnitt in Pfostenhoehe = 4 Teile), ein zusammenhaengender Koerper bis zur Nadel; Pfosten unter dem Druckmindestmass -> geschlossener
   Koerper (Schnitt = 1 Teil); laterne_aus_block: unentschiedene Haube -> Eckenzahl der Pfosten + ANNAHME.
E) 23.11.2026 (Kette 1122q 'Pfosten None', Laterne geschlossen gebaut): offene Zone je Foto aus der Silhouette (Dachfirst unten, Glocke oben fallen heraus), helle Pfosten
   gegen schwarze Krempe per Zeilen-Normierung (Rot-Probe: alte Foto-Normierung sieht sie nicht), geschlossener Koerper -> keine offene Zone; Pfosten-Umkreis in Metern
   aus den Silhouetten ueber 3 Sektoren + Stimmen je Foto; Fotoauswahl je Sektor; Ausreisser-Test mit freiem Massstab (Quadrat aus anderer Richtung bleibt, z-Versatz fliegt)."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import laterne_aus_fotos as LA

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

rng = np.random.default_rng(7)
X = np.arange(-1.5, 1.5, 0.01)

# ---- A: offene Pfosten -----------------------------------------------------------------------------------------------------------------------
def pfosten_bild(n, phase, R, b, az, rausch=0.05):
    s = np.zeros_like(X)
    for x in LA.ecken_x(n, phase, az, R)[0]: s = np.maximum(s, (np.abs(X - x) <= b / 2).astype(float))
    return np.clip(s + rng.normal(0, rausch, len(X)), 0, 1)

for n_w, ph_w in ((4, 87.0), (8, 10.0)):
    R_w, b_w = 0.7, 0.15; beob = []
    for az in np.linspace(-23, 1, 9):
        s = pfosten_bild(n_w, ph_w, R_w, b_w, az)
        e = LA.ausdehnung(s, X); beob.append(dict(az=float(az), x=X, s=s, c=(e[0] + e[1]) / 2, h=(e[1] - e[0]) / 2))
    E, n, ab = LA.ecken_bewerten(beob, offen=True, n_kand=(3, 4, 6, 8, 12), phase_schritt=2.0)
    R = E[n]["R_anteil"] * float(np.median([B["h"] for B in beob]))
    dph = abs(((E[n]["phase"] - ph_w) + 180.0 / n) % (360.0 / n) - 180.0 / n) if n == n_w else 99
    pruef(n == n_w and (E[n]["t"] >= LA.MIN_T or n_w > 4), f"A Pfosten {n_w}-Eck aus 25 Grad Blickrichtung: gefunden {n} (t {E[n]['t']}, Abstand {ab}, Kandidaten " + " ".join(f"{k}:{v['kontrast']:.2f}" for k, v in E.items()) + ")")
    pruef(abs(R - R_w) < 0.05 and dph < 5, f"A Pfosten {n_w}-Eck: Umkreis {R:.3f} (soll {R_w}), Lage {E[n]['phase']} (soll {ph_w} mod {360 / n_w:g}, Abweichung {dph:.1f})")

# ---- B: geschlossene facettierte Haube -------------------------------------------------------------------------------------------------------
def haube_bild(n, phase, az, licht=(0.3, 0.9), naehte=True, rausch=1.0):
    """Helligkeit quer: je sichtbarer Facette konstant (Lambert gegen eine Lichtrichtung in der Ebene), Himmel 250; Naehte = duenne dunkle Linien in Facettenmitte."""
    R = 1.2; xe, ve = LA.ecken_x(n, phase, az, R); I = np.full_like(X, 250.0); L = np.array(licht) / np.linalg.norm(licht)
    a = np.radians(phase + np.arange(n) * 360.0 / n); b = math.radians(az)
    for k in range(n):
        k2 = (k + 1) % n; am = (a[k] + a[k2]) / 2 + (math.pi if k2 == 0 else 0)
        nrm = np.array([math.cos(am), math.sin(am)]); cam = np.array([math.cos(b), math.sin(b)])
        if nrm @ cam <= 0: continue
        x0, x1 = sorted((xe[k], xe[k2])); hell = 60 + 120 * (0.5 + 0.5 * float(nrm @ L))       # Himmelslicht (halbes Lambert): jede Facette eigene Helligkeit
        sel = (X >= x0) & (X <= x1); I[sel] = hell
        if naehte: I[np.abs(X - (x0 + x1) / 2) < 0.012] -= 25
    return I + rng.normal(0, rausch, len(X))

def haube_beob(n, phase, azs, spiegel=False):
    out = []
    for az in azs:
        I = haube_bild(n, phase, az)
        if spiegel: I = I[::-1].copy()
        s = LA.dunkelheit(I); e = LA.ausdehnung(s, X); st = LA.stufe(I, X, LA.STUFE_W_M); inn = (X > e[0] + LA.STUFE_W_M) & (X < e[1] - LA.STUFE_W_M)
        st = np.where(inn, (st - st[inn].mean()) / max(st[inn].std(), 1e-6), 0.0) / 10.0
        out.append(dict(az=float(az), x=X, s=st, c=(e[0] + e[1]) / 2, h=(e[1] - e[0]) / 2))
    return out

azs = np.linspace(-30, 30, 8)
E, n, ab, ds = LA.ecken_bewerten_beide(haube_beob(8, 5.0, azs), offen=False, n_kand=(4, 6, 8, 12), phase_schritt=2.0)
pruef(n == 8 and ds == "kameras", f"B Haube Achteck (Stufen + Naehte) aus 60 Grad: {n}-Eck, Drehsinn {ds}, Abstand {ab} (" + " ".join(f"{k}:{v['kontrast']:.2f}" for k, v in E.items()) + ")")
E, n, ab, ds = LA.ecken_bewerten_beide(haube_beob(8, 5.0, azs, spiegel=True), offen=False, n_kand=(4, 6, 8, 12), phase_schritt=2.0)
pruef(n == 8 and ds == "gespiegelt", f"B gespiegelte Bilder: {n}-Eck, Drehsinn {ds} (soll 8 / gespiegelt - Hinweis auf Seitenverwechslung)")
E, n, ab, ds = LA.ecken_bewerten_beide(haube_beob(4, 20.0, azs), offen=False, n_kand=(4, 6, 8, 12), phase_schritt=2.0)
pruef(n == 4, f"B Haube Quadrat: {n}-Eck (soll 4), Abstand {ab}")

# ---- C: Formfamilie + Zonen ------------------------------------------------------------------------------------------------------------------
zz = np.linspace(0, 2, 21)
zw = [(z, 1.0 + 0.3 * math.sin(math.pi * z / 1.4) if z < 1.4 else 1.0 * (2 - z) / 0.6 * 0.5 + 0.05) for z in zz]
ge = [(z, 1.2 - 0.55 * z) for z in zz]
gs = [(z, 0.1 + 1.1 * (1 - z / 2) ** 2) for z in zz]
pruef(LA.familie_aus_profil(zw) == "zwiebel" and LA.familie_aus_profil(ge) == "gerade" and LA.familie_aus_profil(gs) == "geschweift",
      f"C Familie: Zwiebel {LA.familie_aus_profil(zw)}, Pyramide {LA.familie_aus_profil(ge)}, geschweift {LA.familie_aus_profil(gs)}")
def r_syn(z):
    if z < 0.3: return 1.4 - z                     # Dachfirst unten im Profil (breiter)
    if z < 2.0: return 0.78                        # Pfosten
    if z < 2.4: return 1.30 - 0.2 * (z - 2.0)      # Krempe
    if z < 2.8: return 1.22 - 0.15 * (z - 2.4)     # Taille
    if z < 5.6: return 1.16 + 0.12 * math.sin(math.pi * (z - 2.8) / 2.4) if z < 4.0 else max(0.14, 1.16 - (z - 4.0) * 0.65)
    if z < 6.2: return 0.14 + 0.08 * math.sin(math.pi * (z - 5.6) / 0.6)   # Knauf
    return 0.03
P = [[round(z, 2), r_syn(z), 5] for z in np.arange(0, 7.0, 0.05)]
Z = LA.zonen_aus_profil(P)
pruef(Z is not None and abs(Z["z_pfosten_oben"] - 2.0) < 0.1 and abs(Z["r_pfosten_silh"] - 0.78) < 0.02 and abs(Z["z_krempe"] - 2.0) < 0.15 and 3.2 < Z["z_bauch"] < 4.0
      and 5.3 < Z["z_hals"] < 5.7 and 5.7 < Z["z_knauf"] < 6.1 and abs(Z["r_knauf"] - 0.22) < 0.02,
      "C Zonen: " + (" ".join(f"{k} {v:.2f}" for k, v in Z.items() if k != "i") if Z else "None"))

# ---- D: Bauteil -----------------------------------------------------------------------------------------------------------------------------
import bauteile as BT
haube = [(49.2, 1.15), (49.6, 1.22), (50.0, 1.26), (50.5, 1.2), (51.0, 0.95), (51.5, 0.55), (52.0, 0.16)]
kw = dict(achse=(1.0, -2.0), n=4, phase_grad=87.0, r_pfosten=0.73, b_pfosten=0.15, z_fuss=46.6, z_pfosten_oben=48.4, krempe=dict(z_kante=48.8, r_kante=1.3),
          haube=haube, knauf=(52.35, 0.2), nadel=(53.8, 0.03))
k, h = BT.laterne(**kw)
bb = k.bounding_box(); n_sch = len(k.slice(47.5).decompose()); n_k = len(k.decompose())
pruef(k.volume() > 0 and n_k == 1 and n_sch == 4 and abs(bb[5] - 53.8) < 0.03 and bb[2] < 46.6,
      f"D Laterne 4 offene Pfosten: Teile {n_k}, Schnitt z 47,5 {n_sch} Pfosten, oben {bb[5]:.2f} (soll 53,8), unten {bb[2]:.2f}; Hinweise {h}")
k2, h2 = BT.laterne(**dict(kw, b_pfosten=0.05))
pruef(len(k2.slice(47.5).decompose()) == 1 and len(k2.decompose()) == 1 and any("ANNAHME" in x for x in h2),
      f"D Pfosten 5 cm < 7 cm Druckmindestmass -> geschlossener Koerper (Schnitt {len(k2.slice(47.5).decompose())} Teil), Hinweis {h2[:1]}")
k3, _ = BT.laterne(**dict(kw, n=8, n_haube=8, phase_haube=0.0))
pruef(len(k3.slice(47.5).decompose()) == 8 and len(k3.decompose()) == 1, f"D Achteck-Laterne: {len(k3.slice(47.5).decompose())} Pfosten im Schnitt, {len(k3.decompose())} Koerper")
LF = dict(gueltig=True, achse=[1.0, -2.0], z_fuss=46.6, pfosten=dict(n=4, phase=87.0, R=0.73, breite=0.15, silh_faktor=1.0),
          haube=dict(n=5, phase=10.0, eindeutig=False, abstand=0.01), zonen=dict(z_pfosten_unten=46.6, z_pfosten_oben=48.4, z_krempe=48.8, r_krempe=1.3, z_taille=49.2,
          z_hals=52.0, z_knauf=52.35, r_knauf=0.2, r_hals=0.16), profil=[[z, r, 5] for z, r in haube], nadel_z=None, fotos=[f"foto{i}" for i in range(6)], ausreisser=[])   # Fotos: gestalt_quelle (29.11.)
pb = BT.laterne_aus_block(LF, dict(spitze_z=53.4))
pruef(pb is not None and pb[0]["n_haube"] == 4 and "ANNAHME" in pb[1] and pb[0]["nadel"][0] == 53.4 and pb[0]["knauf"] == (52.35, 0.2),
      f"D laterne_aus_block: Haube unentschieden -> {pb[0]['n_haube'] if pb else None}-Eck wie Pfosten ({pb[1][:40] if pb else ''}...), Nadel aus spitze_foto {pb[0]['nadel'] if pb else None}")
pruef(BT.laterne_aus_block(dict(LF, gueltig=False)) is None, "D ungueltiger Block -> None (Generator baut wie bisher)")

# Generator: Wolkendach bis zum Laternenfuss + Block laterne_foto -> bauteile.laterne statt Drehringen (ein Koerper, 4 Pfosten im Schnitt, bis zur Nadel)
import json, tempfile
from manifold3d import Manifold as M
AX = [1.0, -2.0]; prof = [[round(z, 2), -h, h, -h, h, 500, []] for z in np.arange(40.0, 46.0, 0.5) for h in [3.0 - (3.0 - 0.8) * (z - 40.0) / 6.0]]
SFb = dict(gueltig=True, achse=AX, spitze_z=53.4, hals_halb=0.8, wolke_ende_z=46.0, profil=[[round(z, 2), 0.8, 9, 0.01] for z in np.arange(46.0, 48.4, 0.1)] + [[48.5, 1.3, 9, 0.01]])
with tempfile.TemporaryDirectory() as td:
    pj = os.path.join(td, "dach_profil.json")
    from _test_fotodach import fotodach   # 29.11.2026 Quelle als Feld: Dach nur aus Fotos (synthetisch wie die Scheiben: halb 3,0 bei z 40 -> 0,8 bei z 46)
    json.dump(fotodach(dict(o=AX, d=[1, 0], n=[0, 1], z0=40.0, schritt=0.5, wand_halb=[3, 3], scheiben=prof, spitze_foto=SFb, laterne_foto=dict(LF, nadel_z=53.8)), 40.1, 46.0, 0.8, ueberstand=0.01), open(pj, "w"))
    kg, bel = BT.dach_aus_profil(M.cube((6, 6, 40)).translate((AX[0] - 3, AX[1] - 3, 0)), pj)
    zt = kg.bounding_box()[5]; ns = sum(1 for t in kg.slice(47.5).decompose() if np.hypot(*(np.mean(np.asarray(t.to_polygons()[0]), 0) - AX)) > 0.3)   # 28.11.: Dachkopf an der Achse (bauteile.dach_spitze) ist kein Pfosten
    pruef(abs(zt - 53.8) < 0.05 and len(kg.decompose()) == 1 and ns == 4 and any("Laterne aus Fotokanten" in b["element"] for b in bel),
          f"Generator dach_aus_profil + laterne_foto: oben {zt:.2f} (Nadel 53,8), Koerper {len(kg.decompose())}, Schnitt z 47,5: {ns} Pfosten, Beleg {[b['element'][:40] for b in bel if 'Laterne' in b['element']]}")

# ---- E: offene Zone, Zeilen-Normierung, Fotoauswahl, Stimmen (23.11.2026) -----------------------------------------------------------------------
def zone_bild(n=4, phase=45.0, az=0.0, R=0.7, b=0.15, hell_pf=150.0, offen=True):
    """Helligkeit je Hoehe z 0..1,7 m (5 cm): unten Dachflaeche (breit, 0..0,4), Dachfirst zwischen den Pfosten (0,4..0,6), offene Pfosten (0,6..1,2), Glocke dahinter (1,2..1,7).
    Pfosten HELL (150) gegen Himmel 240; schwarz (30) nur Dach/Glocke - wie am Schwabentor (lindgruene Pfosten, schwarze Krempen-Untersicht)."""
    zz = np.round(np.arange(0.0, 1.71, 0.05), 2); rows = []
    for z in zz:
        I = np.full_like(X, 240.0)
        if z < 0.4: I[np.abs(X) < 1.4 - z] = 60.0
        for x in LA.ecken_x(n, phase, az, R)[0]: I[np.abs(X - x) <= b / 2] = np.minimum(I[np.abs(X - x) <= b / 2], hell_pf)
        if 0.4 <= z < 0.6: I[np.abs(X) < 0.3] = 60.0
        if z >= 1.2 or not offen: I[np.abs(X) < R * 0.95] = 30.0
        rows.append(I + rng.normal(0, 1.0, len(X)))
    return zz, np.array(rows)
zz, Ir = zone_bild(az=10.0)
S = np.array([LA.dunkel_zeile(I, 240.0, 30.0) for I in Ir]); oz, g = LA.offene_zone(S, zz, X)
pruef(oz is not None and abs(oz["z0"] - 0.6) <= 0.06 and abs(oz["z1"] - 1.15) <= 0.06 and oz["zeilen"] >= 8,
      f"E offene Zone aus der Silhouette: {None if oz is None else (oz['z0'], oz['z1'], oz['zeilen'], oz['offen'])} (soll 0,60..1,15; Dachfirst/Glocke draussen) {g or ''}")
x0_ = LA.ecken_x(4, 45.0, 10.0, 0.7)[0][0]; S_alt = np.clip((240.0 - Ir) / (240.0 - 30.0), 0, 1); pf_alt = float(S_alt[15][np.abs(X - x0_) < 0.03].mean())
pruef(pf_alt < LA.DUNKEL and oz is not None and float(oz["s"][np.abs(X - x0_) < 0.03].mean()) > 0.9,
      f"E Rot-Probe Ursache: helle Pfosten mit Foto-Normierung Dunkelheit {pf_alt:.2f} < {LA.DUNKEL} (unsichtbar), mit Zeilen-Normierung sichtbar")
zz, Ic = zone_bild(offen=False); oz, g = LA.offene_zone(np.array([LA.dunkel_zeile(I, 240.0, 30.0) for I in Ic]), zz, X)
pruef(oz is None, f"E geschlossener Koerper (kein Himmel zwischen den Pfosten): keine offene Zone ({g})")
beob = []
for az in list(np.linspace(-14, 2, 5)) + [100.0, 110.0, 150.0, 200.0]:
    zz, Ir = zone_bild(n=4, phase=30.0, az=az, R=0.72)
    oz, _ = LA.offene_zone(np.array([LA.dunkel_zeile(I, 240.0, 30.0) for I in Ir]), zz, X)
    if oz: beob.append(dict(az=float(az), x=X, s=oz["s"], c=oz["c"], h=oz["h"]))
E, n, ab = LA.ecken_bewerten(beob, offen=True, n_kand=(3, 4, 6, 8, 12, 16), phase_schritt=2.0)
st = E[n].get("stimmen", {})
pruef(len(beob) == 9 and n == 4 and abs(E[n]["R"] - 0.72) < 0.04 and st.get("4", 0) >= LA.MIN_FAMILIE and E[n]["t"] >= LA.t_grenze(len(beob)),
      f"E Pfosten 4-Eck aus 3 Sektoren (offene Zonen): {n}-Eck, R {E[n]['R']} (soll 0,72 m), Stimmen {st}, t {E[n]['t']}, Fotos {len(beob)}")
kand = [(50.0 + i, 5.0 + i, f"a{i}") for i in range(12)] + [(30.0, 160.0 + i, f"b{i}") for i in range(3)]
aus = LA.fotos_streuen(kand, je=8, gesamt=40)
pruef(len(aus) == 11 and sum(k[2].startswith("b") for k in aus) == 3, f"E Fotoauswahl je Sektor: {len(aus)} Fotos, davon Gegenseite {sum(k[2].startswith('b') for k in aus)} (soll 11 / 3)")
zp = np.round(np.arange(0, 3, 0.05), 2); pm = {float(z): (0.75 if z < 1.0 else 1.25 if z < 2.0 else 0.3) for z in zp}      # Pfosten / Haube / Knauf
quad = {float(z): (-1.35 * pm[float(z)], 1.35 * pm[float(z)]) for z in zp}
vers = {float(z): (-2.0, 2.0) for z in zp}                                                                      # Fremdkoerper: breite Wand statt Laterne
d1, k1 = LA.profil_abweichung(quad, pm); d2, _ = LA.profil_abweichung(vers, pm)
pruef(d1 < LA.ABW_M and abs(k1 - 1.35) < 0.05 and d2 > LA.ABW_M,
      f"E Ausreisser mit freiem Massstab: Vieleck aus anderer Richtung (x1,35) Abweichung {d1:.3f} (k {k1:.2f}) bleibt; Fremdkoerper {d2:.3f} fliegt (> {LA.ABW_M})")

print(("FEHLER " if fehler else "OK ") + f"test_laterne_aus_fotos: {len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
