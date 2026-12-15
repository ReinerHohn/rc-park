#!/usr/bin/env python3
"""test_klick_ecke_zeigen.py - Klick-Sammelseite zeigt die GESUCHTE Ecke eindeutig (15.12.2026, Zweig klick-ui-1215). Synthetisch, CPU, < 30 s; tools/py.
Anlass: b002 (Vorbau-Dach Nordturm) - gelber Kreis = Mittelpunkt der Finder-Kandidaten lag mitten auf einem Balken, keine Ecke; Satz 'Nord z 11.3 m, vorbau_f00_z106-120'.
Klasse: Die Sammelseite zeigte Finder-Fleckmitten (keine Geometrie) statt der Modellecke/-kante, und Kandidaten ohne Fotokante wurden trotzdem gezeigt.
Z1 modell_ziel: naechste MODELL-Ecke (zwei scharfe Modellkanten, Knick >= KNICK_GRAD) am Fleck; Kantenstuecke ab der Ecke, <= KANTE_ZEIGE_M.
Z2 alltag_satz: Alltagssatz (oben/unten, aussen, Bauteilwort), ohne Bauteilkennung/z-Zahl.
Z3 beispiel_bild: Pfeilspitze = Projektion der Modellecke (+- 2 px), farbige Kantenlinie liegt im Bild auf der projizierten Kante.
Z4 kanten_beleg: Modellecke an Fotokante -> ok; glatte Flaeche -> nicht ok (Ecke wird nicht gezeigt).
Z6 Richtungsabgleich: Foto mit Kanten QUER zur Modellkante (Kabel/Bemalung, starke Struktur am Punkt) -> nicht ok; Foto mit Kante laengs der Modellkanten -> ok;
   Modellkante wenige px neben der Fotokante (Pose-Toleranz) -> ok.
Z5 Seite: Anleitung zugeklappt (<details>), nur die ersten ZUERST Ecken offen, Rest eingeklappt; technische Zeilen eingeklappt; Uebersicht mit Pfeil statt Kreis."""
import os, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, cv2, trimesh
import klick_sammelseite as KSS, ecken_klickseite as KS
fehler = []
def pruefe(b, t):
    print(("ok   " if b else "ROT  ") + t)
    if not b: fehler.append(t)

def kamera(C, ziel, f=1500.0, W=2000, Hh=1500):
    z = np.array(ziel, float) - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z); x /= np.linalg.norm(x); y = np.cross(z, x); Rm = np.stack([x, y, z])
    return dict(rvec=cv2.Rodrigues(Rm)[0].ravel().tolist(), t=(-Rm @ C).tolist(), f_px=f, cx=W / 2, cy=Hh / 2, k1=0.0, bild=[W, Hh])

# Turm 0..4 x 0..4 x 0..20 + Vorbau (kleines Dach) x 4..5, y 1..3, z 10..11 (ragt nach +x = aussen)
turm = trimesh.creation.box(bounds=[[0, 0, 0], [4, 4, 20]]); vorbau = trimesh.creation.box(bounds=[[4, 1, 10], [5, 3, 11]])
M = trimesh.util.concatenate([turm, vorbau]); M.merge_vertices()
fleck = [4.9, 1.25, 10.85]                          # Finder-Fleckmitte: knapp neben der oberen aeusseren Ecke (5, 1, 11)
Z = KSS.modell_ziel(KSS.teilmesh(M, np.array(fleck), 3.0), [fleck])
pruefe(Z is not None and Z["art"] == "Ecke" and np.allclose(Z["punkt"], [5, 1, 11], atol=1e-6), f"Z1 Modellecke gefunden: {Z and Z['punkt']}")
pruefe(Z is not None and len(Z["kanten"]) >= 2 and all(np.linalg.norm(np.subtract(b, a)) <= KSS.KANTE_ZEIGE_M + 1e-6 for a, b in Z["kanten"]), f"Z1 >= 2 Kantenstuecke <= {KSS.KANTE_ZEIGE_M} m")
pruefe(KSS.modell_ziel(KSS.teilmesh(M, np.array([2.0, 2.0, 30.0]), 3.0), [[2.0, 2.0, 30.0]]) is None, "Z1 weit weg vom Modell -> keine Ecke (None, nie erfunden)")

C = np.array([12.0, -6.0, 9.0]); K = kamera(C, [5, 1, 11])
s = KSS.alltag_satz(Z, M, dict(bauteil="vorbau_f00_z100-110", seite="Ost"), K)
pruefe("obere" in s.lower() and "aeussere" in s.lower() and "Vordach" in s and "vorbau_f00" not in s and "z 1" not in s, f"Z2 Alltagssatz: {s}")

with tempfile.TemporaryDirectory() as t:
    W, Hh = 2000, 1500; img = np.full((Hh, W, 3), 90, np.uint8)
    # Foto: Vorbau als helles Polygon (Projektion der 8 Boxecken, konvexe Huelle) -> Fotokante liegt an der Modellkante
    uv = KS.projiziere(K, vorbau.vertices); cv2.fillConvexPoly(img, cv2.convexHull(uv.astype(np.int32)), (230, 230, 230)); p1 = os.path.join(t, "f1.jpg"); cv2.imwrite(p1, img)
    p2 = os.path.join(t, "f2.jpg"); cv2.imwrite(p2, np.full((Hh, W, 3), 128, np.uint8))
    f1 = dict(name="f1", K=K, pfad=p1); f2 = dict(name="f2", K=K, pfad=p2)
    B = KSS.beispiel_bild(f1, Z)
    sp = np.array(B["spitze_px"]); soll = KS.projiziere(K, [Z["punkt"]])[0]
    pruefe(np.allclose(B["spitze_orig"], soll, atol=2.0), f"Z3 Pfeilspitze = Projektion der Modellecke ({B['spitze_orig']} vs {soll.round(1).tolist()})")
    bild = cv2.imdecode(np.frombuffer(__import__("base64").b64decode(B["b64"]), np.uint8), cv2.IMREAD_COLOR)
    a, b = Z["kanten"][0]; m_orig = KS.projiziere(K, [(np.array(a) + np.array(b)) / 2])[0]; mx, my = (m_orig - np.array(B["x0y0"])) * B["skala"]
    px = bild[int(round(my)) - 2:int(round(my)) + 3, int(round(mx)) - 2:int(round(mx)) + 3].reshape(-1, 3).astype(int)
    pruefe(any(p[0] > 150 and p[2] > 150 and p[1] < 110 for p in px), f"Z3 Kantenlinie (Magenta) auf projizierter Modellkante ({px[len(px) // 2].tolist()})")
    pruefe(0 <= sp[0] < bild.shape[1] and 0 <= sp[1] < bild.shape[0], "Z3 Pfeilspitze im Beispielbild")
    # Z6: Kabel quer (zwei dunkle Linien schraeg durch die Ecke, 45/135 Grad gegen die Kanten), sonst Flaeche mit Rauschen
    sp0 = KS.projiziere(K, [Z["punkt"]])[0]; img3 = np.full((Hh, W, 3), 170, np.uint8); rs = np.random.RandomState(3); img3 = np.clip(img3 + rs.randn(Hh, W, 1) * 6, 0, 255).astype(np.uint8)
    kd = [KS.projiziere(K, [b])[0] - KS.projiziere(K, [a])[0] for a, b in Z["kanten"]]; wk = [np.degrees(np.arctan2(d[1], d[0])) for d in kd]
    for wq in (wk[0] + 45, wk[0] - 45):
        d = np.array([np.cos(np.radians(wq)), np.sin(np.radians(wq))]) * 400; cv2.line(img3, tuple((sp0 - d).astype(int)), tuple((sp0 + d).astype(int)), (20, 20, 20), 5)
    p3 = os.path.join(t, "f3.jpg"); cv2.imwrite(p3, img3); f3 = dict(name="f3", K=K, pfad=p3)
    K4 = dict(K, cx=K["cx"] + 4.0); f4 = dict(name="f4", K=K4, pfad=p1)      # Pose 4 px daneben
    L6 = KSS.kanten_beleg([f1, f3, f4], Z["punkt"], ziel=Z)
    pruefe(L6[0]["ok"] and not L6[1]["ok"] and L6[2]["ok"], f"Z6 Richtungsabgleich: laengs ok, quer (Kabel) nicht, 4 px Versatz ok ({[(x['name'], x['ok'], x['grund'][:60]) for x in L6]})")
    pruefe(KSS.zeigen_urteil(L6)[0] and not KSS.zeigen_urteil([L6[0], L6[1]])[0], f"Z6 zeigen nur mit >= 2 belegten Fotos ({KSS.zeigen_urteil([L6[0], L6[1]])[1][:80]})")
    L = KSS.kanten_beleg([f1, f2], Z["punkt"])
    pruefe(L[0]["ok"] and not L[1]["ok"], f"Z4 Kantenbeleg: Foto mit Kante ok, glattes Foto nicht ({[(x['name'], x['ok'], x['grund'][:40]) for x in L]})")
    ub = KS.uebersicht_bauen(KS.fotos_als_kand([f1], np.array(Z["punkt"])), np.array(Z["punkt"]), np.array([Z["punkt"]]), 1.0, zeige=Z)
    pruefe(ub is not None and ub.get("zeige") is True, "Z5 Uebersicht mit Modellkante + Pfeil (zeige)")

pruefe('<details class="anl"' in KS.SEITE and "D.zuerst" in KS.SEITE and "el('details','technik')" in KS.SEITE, "Z5 Seite: Anleitung + technische Zeilen eingeklappt, nur D.zuerst Ecken offen")
pruefe(KSS.ZUERST == 5, "Z5 ZUERST = 5 Ecken offen")
print("TEST KLICK-ECKE-ZEIGEN:", "GRUEN" if not fehler else f"ROT ({len(fehler)})"); sys.exit(1 if fehler else 0)
