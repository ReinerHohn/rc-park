"""test_viewer_v2.py - fester Test (28.11.2026) fuer tools/viewer_v2_bauen.py ohne echte Daten:
(1) COLMAP-Binaerleser: selbst geschriebenes cameras.bin/images.bin (mit Bildpunkten, die uebersprungen werden muessen) -> Name, Pose, Brennweite exakt zurueck;
(2) Kamera -> Modellrahmen: bekannte Sim3 (X_sfm = s R X + t) -> Zentrum und Blickachse im Modell stimmen;
(3) Steg-Klassen: Kamera auf dem Streifen = 1, Kamera daneben mit Blick auf den Streifen = 2, Blick weg = 0.
Exit 0 = bestanden. Python: jedes mit numpy + scipy (z. B. /media/oem/scan/venv-seg/bin/python -I).
"""
import os, sys, struct, tempfile
import numpy as np
from scipy.spatial.transform import Rotation as Ro
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import viewer_v2_bauen as V


def schreiben(d, bilder, kam):
    with open(os.path.join(d, "cameras.bin"), "wb") as f:
        f.write(struct.pack("<Q", 1)); f.write(struct.pack("<iiQQ", 7, 2, kam[0], kam[1])); f.write(struct.pack("<4d", kam[2], kam[0] / 2, kam[1] / 2, 0.01))
    with open(os.path.join(d, "images.bin"), "wb") as f:
        f.write(struct.pack("<Q", len(bilder)))
        for i, (nm, q, t) in enumerate(bilder):
            f.write(struct.pack("<i", i + 1)); f.write(struct.pack("<4d", *q)); f.write(struct.pack("<3d", *t)); f.write(struct.pack("<i", 7)); f.write(nm.encode() + b"\x00")
            n2 = 5 + i; f.write(struct.pack("<Q", n2)); f.write(b"\x01" * 24 * n2)


def main():
    fehler = []
    with tempfile.TemporaryDirectory() as d:
        R1 = Ro.from_euler("xyz", [10, -20, 30], degrees=True); q = R1.as_quat()                  # x y z w
        bilder = [("a.jpg", [q[3], q[0], q[1], q[2]], [1.0, 2.0, 3.0]), ("b b.jpg", [1, 0, 0, 0], [0.0, 0.0, 5.0])]
        schreiben(d, bilder, (4000, 3000, 3200.0))
        B = V.colmap_bilder(d); K = V.colmap_kameras(d)
        if [b[0] for b in B] != ["a.jpg", "b b.jpg"]: fehler.append(f"Namen {[b[0] for b in B]}")
        if not np.allclose(B[0][1], R1.as_matrix(), atol=1e-9) or not np.allclose(B[0][2], [1, 2, 3]): fehler.append("Pose a.jpg falsch gelesen")
        if K[7] != (4000, 3000, 3200.0, 3200.0): fehler.append(f"Kamera {K[7]}")
        # (2) Sim3: Modell -> SfM
        s, Ra, t = 0.1, Ro.from_rotvec([0.3, -0.2, 1.1]).as_matrix(), np.array([0.5, -1.0, 2.0])
        import json
        p = os.path.join(d, "a.json"); json.dump({"transformation": {"s": s, "rvec": Ro.from_matrix(Ra).as_rotvec().tolist(), "t": t.tolist()}}, open(p, "w"))
        P2M, D2M = V.ausrichtung(p); Xm = np.array([3.0, -4.0, 1.65]); Xs = s * Ra @ Xm + t
        if not np.allclose(P2M(Xs), Xm, atol=1e-9): fehler.append("Punkt sfm->modell")
        # Kamera im Modell bei Xm, blickt nach +x (Modell); in SfM: Achse_s = Ra @ e_x
        z_s = Ra @ np.array([1.0, 0, 0]); x_s = Ra @ np.array([0, -1.0, 0]); y_s = np.cross(z_s, x_s); Rcw = np.vstack([x_s, y_s, z_s]); tcw = -Rcw @ Xs
        KP, Z, A = V.pyramiden([("k", Rcw, tcw, 7)], K, P2M, D2M)
        if not np.allclose(Z[0], Xm, atol=1e-9) or not np.allclose(A[0], [1, 0, 0], atol=1e-9): fehler.append(f"Kamera im Modell {Z[0]} {A[0]}")
        if not np.allclose(KP[1:].mean(0), Xm + [V.KAM_TIEFE_M, 0, 0], atol=1e-6): fehler.append("Pyramidenspitze/Bildmitte")
    # (3) Steg-Klassen
    Bj = {"steg": {"mitte_modell_xy": [0, 0], "achse_modell_xy": [1, 0], "laenge_dach_m": 20, "breite_dach_m": 4, "deck_unterkante_z_m": 5, "dach_first_z_m": 10, "laufebene_z_m": 6}}
    g = V.steg_geometrie(Bj)
    Z = np.array([[2.0, 0.5, 7.6], [0.0, -15.0, 1.6], [0.0, -15.0, 1.6], [0.0, 0.5, 1.6]]); A = np.array([[1.0, 0, 0], [0, 1.0, 0.3], [0, -1.0, 0], [0, 1.0, 0]])
    k = V.steg_klassen(Z, A / np.linalg.norm(A, axis=1, keepdims=True), g).tolist()
    if k != [1, 2, 0, 0]: fehler.append(f"Steg-Klassen {k} statt [1, 2, 0, 0] (auf, Blick, weg, unter dem Steg nach oben ausserhalb Hoehe? -> 0)")
    # (4) Modellstaende (28.11.: Nutzer wusste nicht, welcher STL-Stand gezeigt wird): zwei STL -> zwei Staende mit Name/Herkunft, Hoehe aus cm-int16 exakt
    try:
        import trimesh, fast_simplification, json, base64  # noqa: F401
        with tempfile.TemporaryDirectory() as d:
            od = os.path.join(d, "modelle", "probe"); os.makedirs(od)
            json.dump({"name": "Probe", "stl": "x.stl", "stl_massstab": 87, "stl_einheit_mm": True,
                       "rahmen": {"mitte_utm": [0, 0], "xhat_utm": [1, 0], "yhat_utm": [0, 1], "gelaende": 0}}, open(os.path.join(od, "objekt.json"), "w"))
            pf = []
            for i, h in enumerate((100.0, 200.0)):                       # mm im Druck -> 8,7 m / 17,4 m
                b = trimesh.creation.box(extents=[50, 50, h]); b.apply_translation([0, 0, h / 2]); pf.append(os.path.join(d, f"s{i}.stl")); b.export(pf[-1])
            aus = os.path.join(d, "v.html"); alt = sys.argv
            sys.argv = ["x", os.path.join(od, "objekt.json"), aus, "--ohne_dom1", "--ohne_cache", "--stand", f"Bestand A|{pf[0]}|Bestandsordner", "--stand", f"Lauf B|{pf[1]}|Kettenlauf", "--stand_start", "1", "--stand_hinweis", "kommt"]
            try:
                import io, contextlib
                with contextlib.redirect_stdout(io.StringIO()): rc = V.main()
            finally: sys.argv = alt
            s = open(aus).read(); i = s.find('{"name"'); Dj, _ = json.JSONDecoder().raw_decode(s[i:]); St = Dj.get("staende", [])
            if rc != 0 or [x["name"] for x in St] != ["Bestand A", "Lauf B"] or Dj.get("stand_start") != 1 or St[1]["herkunft"] != "Kettenlauf":
                fehler.append(f"Staende rc {rc} {[x.get('name') for x in St]} start {Dj.get('stand_start')}")
            else:
                for x, soll in zip(St, (8.7, 17.4)):
                    import zlib                                           # 29.11.: Netz gepackt (netz_z: zlib + Differenzen, test_viewer_anzeige.py)
                    dq = np.frombuffer(zlib.decompress(base64.b64decode(x["mvz"])), np.int16).reshape(-1, 3); z = np.cumsum(dq, 0, dtype=np.int16)[:, 2].max() / 100
                    if abs(z - soll) > 0.011 or abs(x["hoehe"] - soll) > 0.01: fehler.append(f"Stand {x['name']} Hoehe {z} statt {soll}")
            if "DATA.staende" not in open(V.TPL).read(): fehler.append("Vorlage kennt DATA.staende nicht")
    except ImportError as e: print("Hinweis: Stand-Test ausgelassen (", e, ")")
    if fehler: print("ROT:", "; ".join(fehler)); return 1
    print("OK viewer_v2: COLMAP-Leser, Sim3-Kameras, Steg-Klassen, Modellstaende"); return 0


if __name__ == "__main__":
    sys.exit(main())
