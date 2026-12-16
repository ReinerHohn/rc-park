#!/usr/bin/env python3
"""test_anschlussdach_traufdicke.py - DACHHAUT-DICKE des Anschlussdachs aus Fotokanten (16.12.2026, Planschritt P-B).

Anlass: bauteile.anschlussdach_spaet baute die Dachhaut an der Traufe mit dem Druckmindestmass (MINMM x SCALE ~ 0,07 m, ANNAHME), die Traufstirn kam nicht aus
Fotos. Klasse: Dicke/Stirn eines Dachrands (Traufe) gilt als Bau-Annahme, obwohl die Fotos Ober- und Unterkante der Stirn zeigen.
Messung (generisch, anschlussdach_mass.traufdicke): Unterkante der Stirn = Parallele zur gemessenen Traufkante um h tiefer; je Foto bestes h, Mehrheit/Median ueber
die Fotos (>= MIN_FOTOS, Spreizung >= MIN_SPREIZ).
  D1 Szene A mit Stirn 0,25 m: traufprofil L und R gueltig, Unterkante der Stirn (gemessene Traufkante z_E - Dicke) an der Wahrheit +- TOL_TEST.
  D2 Szene B (gedreht 90 Grad, andere Masse) mit Stirn 0,15 m: ebenso (generisch, kein Sonderfall).
  D3 Bau: anschlussdach_spaet baut an der Traufe die gemessene Dicke (Unterseite an der Wand +- 2 cm), Beleg nennt die Quelle (traufdicke).
  D4 Nullkontrolle Szene A OHNE Stirn (dicke 0): keine Dicke > 0,10 m als gueltig gemeldet (nichts erfunden); Bau faellt auf das Druckmindestmass zurueck (Beleg ANNAHME).
Aufruf: tools/py tools/test_anschlussdach_traufdicke.py   (GPU-Tiefenbild klein, ~1-2 min)
"""
import sys, os, json, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_anschlussdach as T

TOL_TEST = 0.05   # m: halbe kleinste Stirn der Szenen (0,15 m) / 1,5; feiner als das Druckmindestmass 0,07 m

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def unterseite_wand(k_neu_minus_alt, J, s):
    """z der Unterseite des gebauten Teils an der Traufe Seite s (-1 L, +1 R), knapp vor der Wand: Schnitt eines duennen senkrechten Strahls."""
    import trimesh
    m = k_neu_minus_alt.to_mesh(); tm = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3], np.asarray(m.tri_verts), process=False)
    W0 = np.array(J["wand"]["fuss"] + [0.0]); d = np.array(J["wand"]["d"] + [0.0]); e = np.array(J["wand"]["e"] + [0.0])
    t, z = J["querschnitt_wand"][0 if s < 0 else 2]
    X = W0 + (t - s * 0.05) * e - 0.10 * d + np.array([0, 0, z - 1.5])
    loc, _, _ = tm.ray.intersects_location([X], [[0, 0, 1.0]])
    return float(loc[:, 2].min()) if len(loc) else None


def main():
    import manifold3d as m3
    import bauteile as B
    tmp = __import__("pfade").temp_ordner(prefix="traufdicke_")
    mf = lambda t: m3.Manifold(m3.Mesh(np.asarray(t.vertices, np.float32), np.asarray(t.faces, np.uint32)))
    mani = lambda parts: m3.Manifold.batch_boolean([mf(p) for p in parts], m3.OpType.Add)
    try:
        szenen = [("D1", dict(rot_grad=0, wand=4.0, achse_ab=1.4, r_s=1.6, z_t=10.0, r_t=1.9, z_s=12.5, first=12.2, traufe_l=10.4, traufe_r=10.4, w=1.5), 0.25),
                  ("D2", dict(rot_grad=-60, wand=3.5, achse_ab=1.3, r_s=1.5, z_t=9.0, r_t=1.8, z_s=11.6, first=11.2, traufe_l=9.4, traufe_r=9.5, w=1.4), 0.15),
                  ("D4", dict(rot_grad=0, wand=4.0, achse_ab=1.4, r_s=1.6, z_t=10.0, r_t=1.9, z_s=12.5, first=12.2, traufe_l=10.4, traufe_r=10.4, w=1.5), 0.0)]
        for name, p, dk in szenen:
            wahr, H, M_ = T.szene(**p, dicke=dk); modell, _, _ = T.szene(**p, dach=False)
            op, kp, stl, aus = T.aufbau(tmp, name, wahr, modell, H, M_, p["wand"])
            # Traufecken wie im echten Ablauf als NUTZERWAHL (Klickseite -> modelle/<obj>/wahlen/anschlussdach_ecken.json): die gemessene Ecke gleitet bekanntermassen
            # laengs (Grenze LAENGS 0,65 m, test_anschlussdach.py) - die Stirn-Messung braucht die richtige Ecke, ihre Gueltigkeit (>= 3 stuetzende Fotos) prueft die Stufe
            R3 = M_[:3, :3]; ek = {"L": [-p["w"], p["wand"], p["traufe_l"]], "R": [p["w"], p["wand"], p["traufe_r"]], "B": [0.0, p["wand"], p["first"]]}
            wd = os.path.join(os.path.dirname(op), "wahlen"); os.makedirs(wd, exist_ok=True)
            json.dump(dict(quelle=dict(werkzeug="test_anschlussdach_traufdicke (Wahrheit der Szene)", format="ecken_wahl_v1"),
                           ecken={k: dict(punkt=[round(float(x), 4) for x in R3 @ np.array(v, float)], gewaehlt=True, kandidat=1, verfahren="test", klicks=[]) for k, v in ek.items()}),
                      open(os.path.join(wd, "anschlussdach_ecken.json"), "w"))
            rc, J = T.lauf(op, kp, stl, aus); TP = J.get("traufprofil") or {}
            zeile = f"rc {rc}, gueltig {J.get('gueltig')} ({J.get('grund') or [d_.get('grund') for d_ in J.get('daecher', [])]}), traufprofil " + "; ".join(f"{k}: gueltig {TP.get(k, {}).get('gueltig')} Dicke {TP.get(k, {}).get('dicke')} Fotos {TP.get(k, {}).get('n_fotos')}/{TP.get(k, {}).get('gesehen')} Grund {TP.get(k, {}).get('grund')}" for k in "LR")
            if dk > 0:
                # Wahrheit = Unterkante der Stirn ABSOLUT (traufe - dicke): die Dicke haengt an der gemessenen Traufkante z_E; was das Foto zeigt, ist die Unterkante
                qw = J.get("querschnitt_wand") or [[0, 0]] * 3; wahr_u = {"L": p["traufe_l"] - dk, "R": p["traufe_r"] - dk}
                uk = {k: TP.get(k, {}).get("unterkante_z") for k in "LR"}
                ok = rc == 0 and all(TP.get(k, {}).get("gueltig") and uk[k] is not None and abs(uk[k] - wahr_u[k]) <= TOL_TEST for k in "LR")
                pruef(ok, f"{name} Stirn {dk} m gemessen: Unterkante L/R {uk['L']}/{uk['R']} (Wahrheit {wahr_u['L']}/{wahr_u['R']}), Traufkante z_E {qw[0][1]}/{qw[2][1]}; {zeile}"
                      + ("" if ok else f" | je Foto {[(k, TP.get(k, {}).get('je_foto')) for k in 'LR']}"))
            else:
                pruef(not any(TP.get(k, {}).get("gueltig") and float(TP[k]["dicke"]) > 0.10 for k in "LR"), f"{name} Nullkontrolle ohne Stirn: {zeile}")
            if not J.get("gueltig"): continue
            k0 = mani(modell.split(only_watertight=False)); k1, bel = B.anschlussdach_spaet(k0, os.path.join(aus, "anschlussdach.json")); neu = k1 - k0
            zu = [unterseite_wand(neu, J, s) for s in (-1, 1)]; zt = [J["querschnitt_wand"][0][1], J["querschnitt_wand"][2][1]]
            st = [None if u is None else round(z_ - u, 3) for u, z_ in zip(zu, zt)]
            hw = bel[0].get("hinweis", "") + " " + json.dumps(bel[0].get("schwellen_herleitung", []), ensure_ascii=False) if bel else ""
            if dk > 0:
                dmin = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
                soll = [round(max(dmin, z_ - TP[k]["unterkante_z"]), 3) if TP.get(k, {}).get("gueltig") else None for k, z_ in zip("LR", zt)]
                pruef(all(s_ is not None and h_ is not None and abs(s_ - h_) <= 0.02 for s_, h_ in zip(st, soll)) and "traufdicke" in hw,
                      f"D3 Bau {name}: Stirn an der Wand L/R {st} m (gemessen {soll}, Wahrheit {dk}), Beleg nennt traufdicke: {'traufdicke' in hw}")
            else:
                dmin = float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
                pruef(all(s_ is not None and s_ <= 0.10 for s_ in st) and "Druckmindestmass" in hw, f"D4 Bau ohne Stirn: Stirn L/R {st} m (Rueckfall Druckmindestmass {dmin:.3f}), Beleg nennt Druckmindestmass: {'Druckmindestmass' in hw}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
