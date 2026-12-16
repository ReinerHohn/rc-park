#!/usr/bin/env python3
"""test_anschlussdach_luecke.py - VERBINDUNGS-TOR des Anschlussdachs (16.12.2026, Planschritt P-B, KET185): Dachflaeche beruehrt Wand UND Kegel, keine Luecke > 2 mm Modell.
Synthetische Szenen (Turm + Rundkoerper + Kegel, test_anschlussdach.szene; zweite Szene um -60 Grad gedreht, andere Masse = generisch):
  L1 Wahrheit MIT Anschlussdach -> tools/anschlussdach_luecke.messen GRUEN.
  L2 Modell OHNE Anschlussdach (Zustand KET185 28.11.-12.12.) -> ROT (Luecke).
  L3 Bau bauteile.anschlussdach_spaet auf dem Modell ohne Dach -> GRUEN.
  L4 Dach endet 0,5 m vor der Wand-Kegel-Verbindung (Flaeche nicht bis zum Kegel aufgespannt) -> ROT.
  L5 Wand schmaler als die Traufbreite (Traufecke 0,25 m ausserhalb der Wandkante): alter Bau (Eingreifen EIN ueberall) -> ROT (erfundener Stummel sichtbar);
     neuer Bau (_eingriff_nur_in_wand) -> GRUEN, und Wandkontakt bleibt (keine Luecke an der Kehle).
Aufruf: tools/py tools/test_anschlussdach_luecke.py   (CPU, < 1 min)
"""
import sys, os, json, math, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def J_aus(p, H, M_):
    """anschlussdach.json-Dach der Szene (Masse = Wahrheit der Szene, wie sie die Fotostufe liefern wuerde)."""
    R3 = M_[:3, :3]; d = R3 @ [0, -1.0, 0]; e = R3 @ [1.0, 0, 0]; fuss = R3 @ [0, p["wand"], 0]
    return dict(gueltig=True, rund_id="rund0", wand=dict(fuss=fuss[:2].tolist(), d=d[:2].tolist(), e=e[:2].tolist(), abstand=p["achse_ab"]),
                querschnitt_wand=[[-p["w"], p["traufe_l"]], [0.0, p["first"]], [p["w"], p["traufe_r"]]], kehle_wand=None,
                kegel=dict(z_traufe=p["z_t"], r_traufe=p["r_t"], z_spitze=p["z_s"], profil=[[p["z_t"], p["r_t"]], [p["z_s"], 0.0]]),
                schaft_profil=H["profil"], achse=[H["kreis"]["x"], H["kreis"]["y"]], seiten=dict(L=dict(n_fotos=3, gesehen=3, einigkeit="test"), R=dict(n_fotos=3, gesehen=3, einigkeit="test")),
                gestalt_quelle=dict(id="test_luecke", werkzeug="anschlussdach_mass", art="foto", n_fotos=3, fotos_gesehen=3, fotos=["a", "b", "c"]), annahmen=[])


def main():
    import trimesh, manifold3d as m3
    import test_anschlussdach as T, anschlussdach_luecke as L, bauteile as B
    tol = L.TOL_MM * 87 / 1000.0
    mf = lambda t: m3.Manifold(m3.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
    mani = lambda m: m3.Manifold.batch_boolean([mf(p) for p in m.split(only_watertight=False)], m3.OpType.Add)
    tm = lambda k: (lambda me: trimesh.Trimesh(np.asarray(me.vert_properties)[:, :3], np.asarray(me.tri_verts), process=False))(k.to_mesh())
    tmp = __import__("pfade").temp_ordner(prefix="ad_luecke_")
    try:
        szenen = [("A", dict(rot_grad=0, wand=4.0, achse_ab=1.4, r_s=1.6, z_t=10.0, r_t=1.9, z_s=12.5, first=12.2, traufe_l=10.4, traufe_r=10.4, w=1.5)),
                  ("B", dict(rot_grad=-60, wand=3.5, achse_ab=1.3, r_s=1.5, z_t=9.0, r_t=1.8, z_s=11.6, first=11.2, traufe_l=9.4, traufe_r=9.5, w=1.4))]
        for nm, p in szenen:
            wahr, H, M_ = T.szene(**p); ohne, _, _ = T.szene(**p, dach=False); J = J_aus(p, H, M_)
            jp = os.path.join(tmp, f"{nm}.json"); json.dump(J, open(jp, "w"))
            r = L.messen(wahr, J, tol, log=lambda *a: None); pruef(r["gruen"], f"L1 {nm} Wahrheit mit Dach gruen: {r['grund']} (Luecke {r['luecke_max_m']}, bedeckt {r['bedeckt']}, Wand {r['wand_abstand_max_m']})")
            r = L.messen(ohne, J, tol, log=lambda *a: None); pruef(not r["gruen"] and r["luecke_max_m"] > tol, f"L2 {nm} ohne Dach rot: {r['grund']}")
            k0 = mani(ohne); k1, bel = B.anschlussdach_spaet(k0, jp)
            r = L.messen(tm(k1), J, tol, log=lambda *a: None); pruef(r["gruen"], f"L3 {nm} Bau anschlussdach_spaet gruen: {r['grund']} (Luecke {r['luecke_max_m']}, bedeckt {r['bedeckt']})")
            # L4: Dach endet 0,5 m vor der Achse -> Flaeche erreicht den Kegel nicht ueberall
            teil = k1 - k0; d = np.array(J["wand"]["d"] + [0.0]); W0 = np.array(J["wand"]["fuss"] + [0.0])
            q_end = 0.5; kurz = teil.trim_by_plane((d[0], d[1], 0.0), float(np.dot(d, W0) - q_end))       # behaelt q <= q_end
            r = L.messen(tm(k0 + kurz), J, tol, log=lambda *a: None); pruef(not r["gruen"], f"L4 {nm} Dach endet bei q {q_end} m: rot: {r['grund']}")
        # L5: Wand schmaler als Traufbreite (Traufecke R 0,25 m ausserhalb der Wandkante)
        p = dict(szenen[0][1]); ohne, H, M_ = T.szene(**p, dach=False)
        teile = ohne.split(only_watertight=False); turm = max(teile, key=lambda t: t.extents[0] * t.extents[2])
        schmal = trimesh.creation.box(extents=[p["w"] - 0.25 + 4.0, 8, 20]); schmal.apply_translation([(p["w"] - 0.25) - (p["w"] - 0.25 + 4.0) / 2, p["wand"] - 4.0, 10.0])
        rest = [t for t in teile if t is not turm]; modell = trimesh.util.concatenate(rest + [schmal]); J = J_aus(p, H, M_)
        jp = os.path.join(tmp, "L5.json"); json.dump(J, open(jp, "w")); k0 = mani(modell)
        alt, _ = B.anschlussdach_spaet(m3.Manifold(), jp)        # leerer koerper = altes Verhalten (Eingreifen ueberall)
        r = L.messen(tm(k0 + alt), J, tol, log=lambda *a: None)
        pruef(not r["gruen"] and r["eingriff_sichtbar_t"], f"L5 alter Bau ueber die Wandkante rot (Stummel sichtbar bei t {r['eingriff_sichtbar_t'][:3]}): {r['grund']}")
        k1, bel = B.anschlussdach_spaet(k0, jp); r = L.messen(tm(k1), J, tol, log=lambda *a: None)
        pruef(r["gruen"] and not r["eingriff_sichtbar_t"] and r["kehle_ueber_wandkante_m"] > 0.1 and "Stummel ohne Wand entfernt" in bel[0]["hinweis"],
              f"L5 neuer Bau gruen: {r['grund']}, Kehle ueber Wandkante {r['kehle_ueber_wandkante_m']} m, Wandabstand {r['wand_abstand_max_m']}, Beleg: {bel[0]['hinweis'][-90:]}")
        # L6 Kehl-Beleg: Spreizung der stuetzenden Fotos einer KLICK-Ecke wird gerechnet (bisher None); Kehle belegt nur mit >= 3 Fotos und >= MIN_SPREIZ
        import anschlussdach_ecken as AE
        kam = {"a": [10, 0, 0], "b": [0, 10, 0], "c": [7, 7, 0], "d": [10, 0.5, 0], "e": [10, -0.5, 0], "f": [10, 0.2, 0.3]}
        kf = lambda n: dict(rvec=[0.0, 0.0, 0.0], t=(-np.array(kam[n], float)).tolist()) if n in kam else None
        sp_w = AE._wahl_spreizung([0, 0, 0], dict(fotos=[dict(foto=n) for n in "abc"]), kf); sp_e = AE._wahl_spreizung([0, 0, 0], dict(fotos=[dict(foto=n) for n in "def"]), kf)
        P = {k: dict(gueltig=True, n_fotos=3, spreizung_grad=sp_w) for k in "LRB"}; kb1 = AE.kehle_beleg(P)
        P["R"]["spreizung_grad"] = sp_e; kb2 = AE.kehle_beleg(P); P["R"]["spreizung_grad"] = None; kb3 = AE.kehle_beleg(P)
        pruef(abs(sp_w - 90.0) < 0.5 and sp_e < 20 and kb1["belegt"] and not kb2["belegt"] and not kb3["belegt"] and "R" in kb2["fotoauftrag"],
              f"L6 Kehl-Beleg: Spreizung weit {sp_w} / eng {sp_e} Grad, belegt {kb1['belegt']}/{kb2['belegt']}/{kb3['belegt']} (eng bzw. None = ANNAHME + Fotoauftrag '{kb2['fotoauftrag'][:50]}')")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
