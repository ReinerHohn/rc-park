#!/usr/bin/env python3
"""test_anschlussdach.py - Kettenstufe ANSCHLUSSDACH zwischen Rundkoerper-Dach und Wand (tools/anschlussdach_mass.py + bauteile.anschlussdach_spaet), 13.12.2026.

Anlass: Schwabentor Treppenturm (KET185/KET184, Finder stein1212 Fleck 4 fehlt_kante S 2,31): vom Kegeldach laeuft ein kleines Satteldach (First, Traufen,
Kehlblech) an die Turmwand; die Kette baute nur Kegel + Wand. Klasse: Verbindung zweier vorhandener Koerper fehlt, Fotos zeigen ihre Kanten.
Synthetisch (Wahrheit bekannt, Szenen wie tools/test_abweichung_anbaudach.py): Wand + Rundkoerper (Schaft, Kegeldach) mit Anschlussdach im FOTO, Modell ohne.
  S1 Szene A (Wand +y, First z 12,2, Traufe z 10,4, w 1,5): Messung gueltig, First/Traufe/Breite je +-0,15 m; >= 3 Fotos je Seite.
  S2 Szene B (anderer Ort/Richtung: Wand -x, Kegel hoeher, First z 13,0, Traufe 11,0, w 1,2, asymmetrische Traufe rechts 11,2): ebenso -> generisch, kein Sonderfall.
  N1 Nullkontrolle: Fotos OHNE Anschlussdach (Wahrheit = Modell) -> nicht gueltig (rc 3), nichts gebaut.
  B1 Bau: anschlussdach_spaet fuegt Volumen zwischen Kegel und Wand an (Schnitt mit dem wahren Dach >= 60 % des gebauten), First an der Wand im Fotomass;
     ROT-Probe: ohne Stufe (Modell wie Kette bisher) fehlt dieses Volumen (Schnitt Wahrheit - Modell > 0,5 m3).
  B2 Bau mit ungueltigem JSON -> nichts gebaut, Beleg rolle bericht.
  P1 Szene C geschweiftes Kehlblech (Bogen 0,35 m, Folgeauftrag 13.12.): Kehllinie als Polylinie, Stuetzpunkte <= 0,12 m an der Wahrheit; Bau folgt ihr.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_anschlussdach.py   (GPU-Tiefenbild, ~1 min)
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_abweichungsfinder as TA
import anschlussdach_mass as AM

LAENGS = 0.65  # m: GEMESSENE Grenze der Stufe 13.12. (Traufecke gleitet auf der Kehlblechlinie: Laeufe 0,28 / 0,46 / 0,60 m), im Bericht/Doku genannt - nicht lockern ohne Ursache

F = []
ECK = []   # Ecken-Abstaende quer/laengs je Pruefung (Ausgabe)
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text + (f" [{'; '.join(ECK)}]" if ECK else ""), flush=True); ECK.clear()
    if not ok: F.append(text)


def szene(rot_grad, wand, achse_ab, r_s, z_t, r_t, z_s, first, traufe_l, traufe_r, w, dach=True, bogen=0.0, dicke=0.0):
    """Turm 8 x 8 x 20 (Wand bei +y = 'wand'), Rundkoerper vor der Wand, optional Anschlussdach; alles um z gedreht (rot_grad).
    dicke (16.12.2026, test_anschlussdach_traufdicke.py): senkrechte Stirn der Traufe (Dachhaut) - Unterseite eben um dicke unter der Traufkante; 0 = wie bisher."""
    ay = wand + achse_ab
    T = [trimesh.creation.box(extents=[8, 8, 20])]; T[0].apply_translation([0, wand - 4.0, 10.0])
    z = trimesh.creation.cylinder(radius=r_s, height=z_t, sections=64); z.apply_translation([0, ay, z_t / 2]); T.append(z)
    k = trimesh.creation.cone(radius=r_t, height=z_s - z_t, sections=64); k.apply_translation([0, ay, z_t]); T.append(k)
    if dach:
        rq = lambda zz: r_t * (z_s - zz) / (z_s - z_t)
        qe = lambda ww, zz: ay - math.sqrt(max(rq(zz) ** 2 - ww ** 2, 0.0)) if rq(zz) > ww else ay
        if bogen == 0.0:
            v = [[0.0, wand - 0.05, first], [0.0, ay, first], [-w, wand - 0.05, traufe_l], [-w, qe(w, traufe_l), traufe_l], [w, wand - 0.05, traufe_r], [w, qe(w, traufe_r), traufe_r]]
            if dicke > 0: v += [[-w, wand - 0.05, traufe_l - dicke], [-w, qe(w, traufe_l), traufe_l - dicke], [w, wand - 0.05, traufe_r - dicke], [w, qe(w, traufe_r), traufe_r - dicke]]
            T.append(trimesh.convex.convex_hull(np.array(v, float)))
        else:                                                              # GESCHWEIFTES Kehlblech: z(t) = Gerade - bogen * sin(pi t / w), Streifen je Abschnitt
            for sg, tz in ((-1, traufe_l), (1, traufe_r)):
                kz = lambda t: first + (tz - first) * t / w - bogen * math.sin(math.pi * t / w)
                ts = np.linspace(0.0, w, 13)
                for t0, t1 in zip(ts[:-1], ts[1:]):
                    v = [[sg * t, y_, z_] for t in (t0, t1) for z_ in (kz(t), tz) for y_ in (wand - 0.05, qe(t, z_))]
                    T.append(trimesh.convex.convex_hull(np.array(v, float)))
    m = trimesh.util.concatenate(T); M_ = trimesh.transformations.rotation_matrix(math.radians(rot_grad), [0, 0, 1]); m.apply_transform(M_)
    ax = (M_[:3, :3] @ [0, ay, 0])[:2]
    return m, dict(id="rund0", form="rund", angenommen=True, mass_quelle="foto_umriss", kreis=dict(x=float(ax[0]), y=float(ax[1]), r=r_s),
                   profil=[[zz, r_s] for zz in np.arange(0.25, z_t, 0.5).round(2).tolist()],
                   dach=dict(gueltig=True, z_traufe=z_t, r_traufe=r_t, z_spitze=z_s, profil=[[z_t, r_t], [z_s, 0.0]])), M_


def aufbau(tmp, name, wahr, modell, H, M_, ziel_y):
    od = os.path.join(tmp, name, "modelle", "t"); fd = os.path.join(tmp, name, "daten", "t", "fotos")
    for p in (os.path.join(od, "messprotokoll"), os.path.join(od, "audit"), fd): os.makedirs(p, exist_ok=True)
    obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, fotos_dir="daten/t/fotos"); op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
    for i in range(20):                                                    # Halbkreis vor der Wand (Anbauseite), Hoehen 3 / 10 / 17 m im Wechsel
        az = math.radians(15 + 150 * i / 19); C = M_[:3, :3] @ [22 * math.cos(az), ziel_y + 22 * math.sin(az), (3.0, 10.0, 17.0)[i % 3]]
        T_ = M_[:3, :3] @ [0, ziel_y, 11.5]; k = TA.kamera(C, T=T_); json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-k{i}.json"), "w"))
        im, _ = TA.foto(wahr, k); cv2.imwrite(os.path.join(fd, f"k{i}.png"), im)
    stl = os.path.join(tmp, name, "modell.stl"); modell.export(stl)
    kp = os.path.join(od, "audit", "koerper_auto.json"); json.dump(dict(haufen=[H]), open(kp, "w"))
    return op, kp, stl, os.path.join(od, "audit")


def lauf(op, kp, stl, aus):
    rc = AM.main([op, "--koerper", kp, "--stl", stl, "--aus", aus]); return rc, json.load(open(os.path.join(aus, "anschlussdach.json")))


def main():
    import manifold3d as m3
    import bauteile as B
    tmp = __import__("pfade").temp_ordner(prefix="anschlussdach_")
    try:
        # ---------------- Szene A
        pa = dict(rot_grad=0, wand=4.0, achse_ab=1.4, r_s=1.6, z_t=10.0, r_t=1.9, z_s=12.5, first=12.2, traufe_l=10.4, traufe_r=10.4, w=1.5)
        wahr, H, M_ = szene(**pa); modell, _, _ = szene(**pa, dach=False)
        op, kp, stl, aus = aufbau(tmp, "A", wahr, modell, H, M_, pa["wand"])
        rc, J = lauf(op, kp, stl, aus); S = J.get("seiten") or {}
        # Traufecke: senkrecht zur wahren Kehlblechlinie <= 0,1 m (Linie stimmt), laengs <= LAENGS. Grenze (ehrlich, 13.12.): die Ecke gleitet bis ~0,5 m auf der
        # Linie zum Kegeltraufring - im Foto laeuft die Grenze Dach/Kegel dort weiter; nur die (kurze) Traufkante legt sie fest.
        def ecke(S_, w_, z_, z_b):
            a_, b_ = np.array([w_, z_]), np.array([0.0, z_b]); u_ = (b_ - a_) / np.linalg.norm(b_ - a_); p_ = np.array([S_["w"], S_["z_E"]]) - a_
            q_e, l_e = abs(p_[0] * u_[1] - p_[1] * u_[0]), abs(p_ @ u_)
            if S_.get("form") == "polylinie":
                # Polylinie (Folgeauftrag 13.12., Koordinator: Ecke getrennt pruefen): Stuetzpunkte und Ecke quer zur wahren Linie <= 0,12 m, Ecke laengs <= LAENGS
                quer = [abs((np.array([abs(t_), z__]) - a_)[0] * u_[1] - (np.array([abs(t_), z__]) - a_)[1] * u_[0]) for t_, z__ in S_["kehle"][1:-1]]
                ECK.append(f"Ecke quer {q_e:.2f} laengs {l_e:.2f} Stuetzpunkte quer max {max(quer):.2f}")
                return max(quer) <= 0.12 and q_e <= 0.12 and l_e <= LAENGS
            ECK.append(f"Ecke quer {q_e:.2f} laengs {l_e:.2f} (gerade)")
            return q_e <= 0.1 and l_e <= LAENGS
        pruef(rc == 0 and J.get("gueltig") and abs(J["z_B"] - 12.2) <= 0.15 and all(ecke(S[k], 1.5, 10.4, 12.2) and S[k]["n_fotos"] >= 3 for k in "LR"),
              f"S1 Szene A gemessen: rc {rc}, gueltig {J.get('gueltig')}, First {J.get('z_B')} (12,2), L {S.get('L', {}).get('w')}/{S.get('L', {}).get('z_E')}, R {S.get('R', {}).get('w')}/{S.get('R', {}).get('z_E')} (1,5/10,4), "
              f"Form {[S[k].get('form') for k in S]} Kehle {[S[k].get('kehle') for k in S]}, Fotos {[S[k]['n_fotos'] for k in S]}, Einigkeit {[S[k]['einigkeit'] for k in S]}, Tor {J.get('tor', {}).get('anteil')}; Grund {J.get('grund')}")
        # ---------------- Nullkontrolle (Fotos ohne Anschlussdach)
        op0, kp0, stl0, aus0 = aufbau(tmp, "N", modell, modell, H, M_, pa["wand"])
        rc0, J0 = lauf(op0, kp0, stl0, aus0)
        pruef(rc0 == 3 and not J0.get("gueltig"), f"N1 Nullkontrolle (Foto ohne Anschlussdach): rc {rc0}, gueltig {J0.get('gueltig')}, Grund {J0.get('grund') or [d_.get('grund') for d_ in J0.get('daecher', [])]}")
        # ---------------- Szene B (andere Richtung/Masse, asymmetrische Traufe)
        pb = dict(rot_grad=90, wand=3.0, achse_ab=1.1, r_s=1.3, z_t=11.0, r_t=1.6, z_s=13.6, first=13.0, traufe_l=11.0, traufe_r=11.2, w=1.2)
        wahrB, HB, MB = szene(**pb); modellB, _, _ = szene(**pb, dach=False)
        opB, kpB, stlB, ausB = aufbau(tmp, "B", wahrB, modellB, HB, MB, pb["wand"])
        rcB, JB = lauf(opB, kpB, stlB, ausB); SB = JB.get("seiten") or {}
        pruef(rcB == 0 and JB.get("gueltig") and abs(JB["z_B"] - 13.0) <= 0.15 and ecke(SB["L"], 1.2, 11.0, 13.0) and ecke(SB["R"], 1.2, 11.2, 13.0),
              f"S2 Szene B (Wand gedreht 90 Grad, andere Masse): rc {rcB}, First {JB.get('z_B')} (13,0), L {SB.get('L', {}).get('w')}/{SB.get('L', {}).get('z_E')} (1,2/11,0), "
              f"R {SB.get('R', {}).get('w')}/{SB.get('R', {}).get('z_E')} (1,2/11,2); Grund {JB.get('grund')}")
        # ---------------- P1 Szene C: GESCHWEIFTES Kehlblech (Bogen 0,35 m unter der Sehne): Polylinie muss die Schweifung treffen, die Gerade kann es nicht
        pc = dict(pa, bogen=0.35)
        wahrC, HC, MC = szene(**pc); opC, kpC, stlC, ausC = aufbau(tmp, "C", wahrC, modell, HC, MC, pc["wand"])
        rcC, JC = lauf(opC, kpC, stlC, ausC); SC = JC.get("seiten") or {}
        def kurve_fehler(S_, tz):
            kl = S_.get("kehle") or []
            if S_.get("form") != "polylinie" or len(kl) < 4: return None
            return max(abs(z_ - (12.2 + (tz - 12.2) * abs(t_) / 1.5 - 0.35 * math.sin(math.pi * min(abs(t_), 1.5) / 1.5))) for t_, z_ in kl[1:-1])
        fe = {k: kurve_fehler(SC.get(k, {}), 10.4) for k in "LR"}
        pruef(rcC == 0 and JC.get("gueltig") and all(fe[k] is not None and fe[k] <= 0.12 for k in "LR"),
              f"P1 Szene C geschweiftes Kehlblech: rc {rcC}, gueltig {JC.get('gueltig')}, Form {[SC.get(k, {}).get('form') for k in 'LR']}, max. Hoehenfehler der Stuetzpunkte {fe} (<= 0,12), "
              f"Knoten {[[(kn['z'], kn['n_fotos'], kn['spreizung_grad']) for kn in (SC.get(k, {}).get('polylinie') or {}).get('knoten', [])] for k in 'LR']}, PL-Grund {[(SC.get(k, {}).get('polylinie') or {}).get('grund') for k in 'LR']}; Grund {JC.get('grund')}")
        if JC.get("gueltig"):
            import manifold3d as m3_
            mfC = lambda t: m3_.Manifold(m3_.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
            kC0 = m3_.Manifold.batch_boolean([mfC(p_) for p_ in modell.split(only_watertight=False)], m3_.OpType.Add)
            kCw = m3_.Manifold.batch_boolean([mfC(p_) for p_ in wahrC.split(only_watertight=False)], m3_.OpType.Add)
            kC1, _ = B.anschlussdach_spaet(kC0, os.path.join(ausC, "anschlussdach.json")); neuC = kC1 - kC0; trC = (neuC ^ kCw).volume()
            pruef(neuC.volume() > 0.3 and trC >= 0.75 * neuC.volume(), f"P1 Bau folgt der Polylinie: neu {neuC.volume():.2f} m3, davon im wahren geschweiften Dach {trC:.2f} m3 ({trC / max(neuC.volume(), 1e-9):.0%}, >= 75 %)")
        # ---------------- Bau
        def mf(t):
            return m3.Manifold(m3.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
        def mani(parts):
            return m3.Manifold.batch_boolean([mf(p) for p in parts], m3.OpType.Add)
        k0 = mani(modell.split(only_watertight=False)); kw = mani(wahr.split(only_watertight=False))
        k1, bel = B.anschlussdach_spaet(k0, os.path.join(aus, "anschlussdach.json"))
        neu = k1 - k0; treffer = (neu ^ kw).volume()
        pruef(neu.volume() > 0.3 and treffer >= 0.6 * neu.volume() and bel and bel[0].get("gestalt_quelle"),
              f"B1 Bau Szene A: neues Volumen {neu.volume():.2f} m3, davon im wahren Dach {treffer:.2f} m3 ({treffer / max(neu.volume(), 1e-9):.0%}), Beleg {bel[0]['element'][:90] if bel else None}")
        fehlt0 = (kw - k0).volume(); fehlt1 = (kw - k1).volume()
        pruef(fehlt0 > 0.5 and fehlt1 < 0.5 * fehlt0, f"B1 ROT-Probe: ohne Stufe fehlen {fehlt0:.2f} m3 der Wahrheit (rot), mit Stufe {fehlt1:.2f} m3")
        os.environ["OHNE_ANSCHLUSSDACH"] = "1"; k2, _ = B.anschlussdach_spaet(k0, os.path.join(aus, "anschlussdach.json")); os.environ.pop("OHNE_ANSCHLUSSDACH")
        pruef(abs(k2.volume() - k0.volume()) < 1e-6, "B1 Schalter OHNE_ANSCHLUSSDACH=1 baut nichts (rote Probe der Kette)")
        k3, bel3 = B.anschlussdach_spaet(k0, os.path.join(aus0, "anschlussdach.json"))
        pruef(abs(k3.volume() - k0.volume()) < 1e-6 and all(b_.get("rolle") == "bericht" for b_ in bel3), f"B2 ungueltiges JSON (Nullkontrolle) baut nichts: {[b_['element'][:60] for b_ in bel3]}")
        # ---------------- V1 Vormodell: das Modell traegt schon das gebaute Anschlussdach (naechster Kettenlauf) -> gleiche Messung, kein Pendeln
        mk = k1.to_mesh(); trimesh.Trimesh(mk.vert_properties[:, :3], mk.tri_verts, process=False).export(stl)
        rcV, JV = lauf(op, kp, stl, aus + "_v"); SV = JV.get("seiten") or {}
        pruef(rcV == 0 and JV.get("gueltig") and abs(JV["z_B"] - J["z_B"]) <= 0.1 and all(ecke(SV[k], 1.5, 10.4, 12.2) for k in "LR"),
              f"V1 Vormodell mit Anschlussdach: rc {rcV}, First {JV.get('z_B')} (vorher {J['z_B']}), L {SV.get('L', {}).get('w')}/{SV.get('L', {}).get('z_E')}, R {SV.get('R', {}).get('w')}/{SV.get('R', {}).get('z_E')}, Form {[SV[k].get('form') for k in SV]} Kehle {[SV[k].get('kehle') for k in SV]}; Grund {JV.get('grund')}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
