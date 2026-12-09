#!/usr/bin/env python3
"""test_rund_schaft_ringe.py - Rundkoerper-Schaft ohne erfundene Ringkanten (09.12.2026, Befund TOR72, Planschritt G5).
Anlass: endmodell_tor rund_x2y23z1 (Treppenturm Schwabentor) NICHT BELEGT, Praezision 0,498 (Lauf kurz_20261209_142513, wieder 0,496 in 154955): im glatten
Putz-Zylinder ~10 waagrechte Ringe, die kein Foto zeigt. Ursache-KLASSE "Drehprofil als Stapel ueberlappender Kegelstuempfe": bauteile.drehkoerper_aus_wolkenrest
(und stabkoerper_aus_wolkenrest) bauten je Profilhoehenpaar M.cylinder(z1 - z0 + 0.005, r0, r1) - die 5-mm-Ueberlappung laesst an JEDER Hoehe mit Radiuswechsel
eine waagrechte Mikrostufe (90-Grad-Knick) stehen; teil_fotoform.feinkanten_modell zeichnet sie als Modellkante (Normalensprung > 25 Grad). Haube/Kegeldach
hatten dieselbe Klasse am 30.11. (drehprofil_koerper), der Schaft nicht.
A) ECHTE EINGABE (tools/testdaten/tor72_treppenturm_rund0.json = audit/koerper_auto.json rund0 des Laufs): gebauter Schaft hat KEINE Knickkante (> 25 Grad) auf
   Hoehen, an denen das Profil selbst nicht um > 25 Grad knickt (erlaubte Hoehen werden aus dem Profil berechnet, nicht eingetragen).  Vorher: 13 Ringhoehen.
B) Gestalt unveraendert: Radius an jeder Profilhoehe = Profilradius (Mehrheit der Facetten-Ecken, Toleranz Sehnenfehler), Kranz (echter Knick) bleibt Kante.
C) Varianten in EINEM Test: Profil mit Kappung (Fototextur-Abflachung), synthetisches Rauschprofil, Stab (stabkoerper_aus_wolkenrest).
D) Gegenprobe/Nullkontrolle: Kegeldach (kegeldach_teile) und Laterne (drehprofil_koerper) bauen schon einen Drehkoerper - weiterhin 0 erfundene Ringe; glattes
   Profil (alle r gleich) -> 0 Ringe; ein ECHTER Absatz (r-Sprung) MUSS als Kante bleiben (sonst waere der Test blind).
E) Quelltext: kein Stumpf-Stapel (cylinder(...+ 0.005, r0, r1)) mehr in den Bausteinen, keine Einzelwerte des Treppenturms im Code.
Nur temp_ordner, < 30 s."""
import sys, os, json, re, inspect, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

try:
    import bauteile as BT, trimesh
    from manifold3d import Manifold as M
except ImportError as e_:
    print(f"FEHLER: Generator nicht importierbar ({e_}) - mit ~/.venvs/rcpark bzw. tools/py starten"); sys.exit(1)

WINKEL = 25.0       # = teil_fotoform.FEIN_NORMAL_GRAD (ab hier zeichnet die Feinmessung eine Modellkante)
try:
    import teil_fotoform as TF; WINKEL = float(TF.FEIN_NORMAL_GRAD)
except Exception: pass
TD = temp_ordner("rundschaft_")
FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "testdaten", "tor72_treppenturm_rund0.json")


def netz(k):
    m = k.to_mesh(); return trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=True)


def knick_hoehen(P, winkel=WINKEL):
    """Hoehen, an denen das PROFIL selbst um > winkel knickt (Steigungswechsel der Mantellinie r(z)); dort darf das Modell eine Kante haben."""
    pr = [(0.0, P[0][1])] + [(p[0], p[1]) for p in P]; out = []
    for (za, ra), (zb, rb), (zc, rc) in zip(pr[:-2], pr[1:-1], pr[2:]):
        a1 = math.degrees(math.atan2(rb - ra, zb - za)); a2 = math.degrees(math.atan2(rc - rb, zc - zb))
        if abs(a2 - a1) > winkel: out.append(zb)
    return out + [pr[-1][0]]


def ringe(t, x, y, z_lo, z_hi, erlaubt, tol=0.03, winkel=WINKEL):
    """Hoehen (1 cm) waagrechter Modellkanten (> winkel) auf dem Mantel zwischen z_lo..z_hi, die nicht an einer erlaubten Profil-Knickhoehe liegen."""
    ang = np.degrees(t.face_adjacency_angles); E = t.vertices[t.face_adjacency_edges[ang > winkel]]
    d = E[:, 1] - E[:, 0]; L = np.linalg.norm(d, axis=1); mz = E.mean(1)[:, 2]
    waag = np.abs(d[:, 2]) < 0.2 * np.maximum(L, 1e-9)
    am_koerper = np.hypot(E.mean(1)[:, 0] - x, E.mean(1)[:, 1] - y) < 3.0          # nur dieser Rundkoerper (Hilfskoerper des Tests liegt 40 m weg)
    s = waag & am_koerper & (mz > z_lo) & (mz < z_hi) & np.array([min([abs(z - e) for e in erlaubt] or [9]) > tol for z in mz])
    return sorted(set(np.round(mz[s], 2).tolist()))


def bau_rund(H):
    kp = os.path.join(TD, "k.json"); json.dump(dict(haufen=[H]), open(kp, "w"))
    return BT.drehkoerper_aus_wolkenrest(M.cube((0.3, 0.3, 0.3)).translate((-40, -40, 0)), kp)


def r_mehrheit(t, x, y, z, tol=0.004):
    V = t.vertices; s = np.abs(V[:, 2] - z) < tol
    return float(np.median(np.hypot(V[s, 0] - x, V[s, 1] - y))) if s.sum() >= 8 else float("nan")


# ---- A/B echte Eingabe
H = json.load(open(FIX)); x, y = H["kreis"]["x"], H["kreis"]["y"]
H0 = dict(H); H0.pop("kappung", None)
k, bel = bau_rund(H0); t = netz(k)
kd_z = float(H["dach"]["z_traufe"]) if (H.get("dach") or {}).get("gueltig") else None
P = [p for p in H["profil"] if kd_z is None or p[0] < kd_z - 0.07]          # wie der Generator: Profil unter dem Traufbrett (Druckmindestmass)
erl = knick_hoehen(P)
rg = ringe(t, x, y, 0.05, P[-1][0] - 0.01, erl)
print(f"    (Profil {len(P)} Hoehen, erlaubte Knickhoehen aus dem Profil {erl})")
pruef(not rg, f"A echtes Treppenturm-Profil: keine erfundene Ringkante im Schaft (gefunden {len(rg)} Hoehen {rg[:12]})")
abw = [(p[0], round(r_mehrheit(t, x, y, p[0]) - p[1], 4)) for p in P if p[0] < erl[0] - 0.05 if not math.isnan(r_mehrheit(t, x, y, p[0]))]
sehne = p_s = max(p[1] for p in P) * (1 - math.cos(math.pi / max(48, int(np.ceil(2 * np.pi * max(p[1] for p in P) / 0.0696)))))
pruef(abw and max(abs(a) for _, a in abw) <= sehne + 0.002, f"B Gestalt = Profil: max |r_Modell - r_Profil| {max(abs(a) for _, a in abw) if abw else None} <= Sehnenfehler {sehne:.4f} m ({len(abw)} Hoehen)")
kr = [e for e in erl[:-1]]
if kr:
    ang = np.degrees(t.face_adjacency_angles); E = t.vertices[t.face_adjacency_edges[ang > WINKEL]]; mz = E.mean(1)[:, 2]
    pruef(all(np.any(np.abs(mz - e) < 0.03) for e in kr), f"B echter Profilknick (Kranz z {kr}) bleibt Modellkante")

# ---- C Varianten
k2, bel2 = bau_rund(H); t2 = netz(k2)
kap_z = [float(K[z_]) for K in H.get("kappung") or [] for z_ in ("z0", "z1")]                      # gemessene Enden der Abflachung = eigene (Fototextur-)Kante, nicht Stapel
rg2 = ringe(t2, x, y, 0.05, P[-1][0] - 0.01, erl + kap_z)
pruef(not rg2, f"C1 mit Kappung (Fototextur-Abflachung, {len(H.get('kappung') or [])} Sektoren, Enden {sorted(set(kap_z))} erlaubt): keine Ringkante ({rg2[:12]})")
rng = np.random.default_rng(7)
Ps = [[0.75 + 0.5 * i, round(1.2 + 0.012 * rng.standard_normal(), 3), 50] for i in range(16)]
Hs = dict(id="s", form="rund", kreis=dict(x=5.0, y=-3.0, r=1.2, rest=0.02), punkte=900, profil=Ps, kasten=[3, -5, 0, 7, -1, 9])
k3, _ = bau_rund(Hs); t3 = netz(k3); rg3 = ringe(t3, 5.0, -3.0, 0.05, Ps[-1][0] - 0.01, knick_hoehen(Ps))
pruef(not rg3, f"C2 synthetisches Rauschprofil (sigma 1,2 cm, 16 Hoehen, Wolken-Rundkoerper): keine Ringkante ({rg3[:12]})")
Pst = [[2.0 + 0.25 * i, round(0.08 + 0.01 * (i % 3), 3), 40] for i in range(12)]
Hst = dict(id="st", form="stab", punkte=500, mass=dict(x=-6.0, y=4.0, z0=2.0, z1=5.0, r=0.09, rest=0.01, profil=Pst))
kp = os.path.join(TD, "st.json"); json.dump(dict(haufen=[Hst]), open(kp, "w"))
k4, _ = BT.stabkoerper_aus_wolkenrest(M.cube((0.3, 0.3, 0.3)).translate((-40, -40, 0)), kp); t4 = netz(k4)
rmin = 0.5 * float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
Pst_b = [[z, max(r, rmin)] for z, r, _ in Pst]
rg4 = ringe(t4, -6.0, 4.0, 1.7, Pst_b[-1][0] - 0.01, knick_hoehen(Pst_b))
pruef(not rg4, f"C3 Stab (stabkoerper_aus_wolkenrest, Radius im Druckmass-Wechsel): keine Ringkante ({rg4[:12]})")

# ---- D Gegenprobe / Nullkontrolle
Pg = [[0.75 + 0.5 * i, 1.0, 50] for i in range(10)]
k5, _ = bau_rund(dict(id="g", form="rund", kreis=dict(x=0, y=0, r=1.0, rest=0.02), punkte=900, profil=Pg, kasten=[-2, -2, 0, 2, 2, 6])); t5 = netz(k5)
pruef(not ringe(t5, 0, 0, 0.05, Pg[-1][0] - 0.01, []), "D1 glattes Profil (alle r gleich): 0 Ringkanten")
Pa = [[0.75 + 0.5 * i, 1.0 if i < 5 else 1.25, 50] for i in range(10)]
k6, _ = bau_rund(dict(id="a", form="rund", kreis=dict(x=0, y=0, r=1.0, rest=0.02), punkte=900, profil=Pa, kasten=[-2, -2, 0, 2, 2, 6])); t6 = netz(k6)
ra = ringe(t6, 0, 0, 0.05, Pa[-1][0] - 0.01, [])
pruef(len(ra) >= 1, f"D2 Rot-Probe: echter Absatz (r 1,00 -> 1,25) wird als Kante gemessen ({ra}) - der Zaehler ist nicht blind")
kd, _ = BT.kegeldach_teile(H.get("dach"), x, y, H["profil"], 176)
if kd:
    t7 = netz(kd[1][0]); PR = [(z, r) for z, r in H["dach"]["profil"]]
    erl7 = [kd[0], H["dach"]["z_traufe"]] + [z for (za, ra_), (z, r), (zc, rc) in zip(PR[:-2], PR[1:-1], PR[2:])
                                            if abs(math.degrees(math.atan2(rc - r, zc - z)) - math.degrees(math.atan2(r - ra_, z - za))) > WINKEL]
    rg7 = ringe(t7, x, y, H["dach"]["z_traufe"] + 0.02, H["dach"]["profil"][-2][0], erl7)
    pruef(not rg7, f"D3 Nullkontrolle Kegeldach (drehprofil_koerper seit 30.11.): keine erfundene Ringkante ({rg7[:8]})")
lat = BT.drehprofil_koerper((0.0, 0.0), [(10.0, 0.6), (10.3, 0.62), (10.6, 0.55), (10.9, 0.4), (11.2, 0.2)], 32)
pruef(not ringe(netz(lat), 0, 0, 10.05, 11.15, knick_hoehen([[10.0, 0.6], [10.3, 0.62], [10.6, 0.55], [10.9, 0.4], [11.2, 0.2]])),
      "D4 Nullkontrolle Laternenhaube (drehprofil_koerper): keine erfundene Ringkante")

# ---- F Schlitzfenster: Messung als Kettenstufe (Klasse "Baustein ohne Kettenstufe", wie KET51) + Bau im neuen Schaft (echte Messung des Laufs)
import zylinder_oeffnung_mass as ZO
b = ZO.schlitz_bereich(dict(haufen=[H]))
zk_ = next((p[0] for p, q in zip(H["profil"][:-1], H["profil"][1:]) if q[1] > 1.08 * float(np.median([x[1] for x in H["profil"]]))), None)
pruef(b is not None and b["id"] == H["id"] and b["az"] == [-180.0, 180.0] and b["z"][0] == 0.0 and abs(b["z"][1] - zk_) < 1e-6,
      f"F1 schlitz_bereich: ganzer Mantel, Schaft bis Kranz-Unterkante aus dem Profil ({b and b['z']}, Kranz {zk_})")
pruef(ZO.schlitz_bereich(dict(haufen=[dict(H, mass_quelle=None)])) is None, "F2 Rundkoerper ohne Foto-Umriss (Wolke) -> nichts messen (Gestalt nur aus Fotokanten)")
gk = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py")).read()
pruef('"bauplan_zylinder_schlitze"' in gk and re.search(r'"--art", "schlitz"', gk) is not None, "F3 gesamtkette: Stufe bauplan_zylinder_schlitze (zylinder_oeffnung_mass --art schlitz)")
import bauteil_schleife as BS
pruef("bauplan_zylinder_schlitze" in BS.FAMILIEN["treppenturm"]["stufen"], "F4 Teilbau-Familie treppenturm rechnet die Stufe")
SJ = os.path.join(os.path.dirname(FIX), "tor72_treppenturm_schlitze.json"); J = json.load(open(SJ))
ks, bs = BT.zylinder_schlitze_spaet(k2, SJ); ts = netz(ks); ok_ = []
for o in [o for o in J["oeffnungen"] if o.get("gueltig")]:
    A = math.radians(o["azimut"]); zm = 0.5 * (o["z0"] + o["z1"]); rr = float(J["radius"]) - 0.05
    ok_.append(not ts.contains([[J["achse"][0] + rr * math.cos(A), J["achse"][1] + rr * math.sin(A), zm]])[0])
pruef(ok_ and all(ok_), f"F5 gemessene Schlitze ({len(ok_)}, lauf 154955) sind Loecher im Schaft: {ok_}")
pruef(len([x for x in bs if "Schlitzfenster" in x["element"] and x.get("gestalt_quelle")]) == len(ok_), "F6 jeder Schlitz mit Beleg + gestalt_quelle (Foto)")

# ---- E Quelltext
for f in (BT.drehkoerper_aus_wolkenrest, BT.stabkoerper_aus_wolkenrest, BT.schaft_aus_profil):
    src = re.sub(r'"""[\s\S]*?"""', "", inspect.getsource(f)); src = "\n".join(l.split("#")[0] for l in src.splitlines())   # ohne Docstring/Kommentare
    pruef(not re.search(r"cylinder\([^)]*\+\s*0\.005\s*,\s*r\w*\s*,\s*r\w*", src), f"E {f.__name__}: kein Kegelstumpf-Stapel mit Ueberlappung")
    pruef(not re.search(r"1\.6[0-9]{2}|1\.945|22\.81|11\.4[0-9]", src), f"E {f.__name__}: keine Treppenturm-Einzelwerte")

print("FEHLER:", len(fehler)) if fehler else print("alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)
