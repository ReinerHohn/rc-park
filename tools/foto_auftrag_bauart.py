#!/usr/bin/env python3
"""foto_auftrag_bauart.py - FOTOAUFTRAG fuer Bauart-Bestandteile, die die vorhandenen Fotos nicht trennscharf zeigen (30.11.2026, Runde 4).
Warum: Pruefsatz Runde 2+3 - Tuermchen-Kegel statt Haube und offene Traufe waren am Foto nicht von V3 zu trennen (Form/Loch nicht trennscharf).
Die Bauart-Invariante (tools/bauart_invarianten.py) meldet das nur am Modell; damit die GESTALT aus Fotokanten kommt, braucht es Fotos, die genau
diesen Bestandteil zeigen:
  profil      (Haube, Zeltdach-Knick): Umriss gegen den Himmel = Blick fast waagrecht (Hoehenwinkel <= PROFIL_GRAD), aus >= 3 Richtungen mit
              >= 60 Grad Abstand (Formfamilie aus >= 3 Fotos), Aufloesung soll_mpp (Ausschwung >= Druckmass 0,07 m mit >= 5 px).
  untersicht  (Traufkasten): je Seite steil von unten (Hoehenwinkel >= UNTEN_GRAD) ausserhalb der Traufe, damit Untersicht und Stirn-Unterkante
              im Bild liegen. Seite schon belegt (vorhandenes Foto steil genug + Aufloesung) -> kein Auftrag.
Standorte: Kamerastandorte vorhandener Fotos (Teilmitte + blick * tiefe_m aus mess_<modell>.json, teil_fotoform), bei zu steilem/flachem Blick entlang
derselben Richtung verschoben; Lage per objekt.json rahmen -> UTM -> Breite/Laenge (Gegenprobe 30.11.: 8 Handyfotos 23.11. mit GPS, Abweichung 1-4 m).
Format wie tools/foto_auftrag.py (<aus>.json 'auftraege'), zusaetzlich 'bauart', 'zone', 'hoehenwinkel_grad'.
Aufruf: foto_auftrag_bauart.py <objekt.json> <mess_modell.json> <teile_dir (Zonen-STL, mm)> <aus.json> [--zonen z1 z2 ...]
Verwandt: tools/foto_auftrag.py (Vorlaeufer, Format), tools/foto_auftrag_lage.py, tools/bauart_invarianten.py.
Grenzen: kennt keine Strassen/Gebaeude - ein verschobener Standort kann verbaut sein (Feld 'rat' sagt dann: so nah wie moeglich, Richtung halten).
"""
import os, sys, json, math, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seiten_luecken import utm32_nach_geo
from foto_auftrag import himmelsrichtung
import bauart_invarianten as BI

DRUCK_M = 0.0696          # Druckmass 0,8 mm H0 real (rueckprojektion.DRUCK_MIN_M)
SOLL_MPP = DRUCK_M / 5    # Bestandteil >= Druckmass mit >= 5 px aufloesen (Kantenlage +-1 px) -> 0,014 m/px
PROFIL_GRAD = 20.0        # Umriss gegen den Himmel: Blick hoechstens 20 Grad steil (Drehprofil im Schattenriss)
UNTEN_GRAD = 55.0         # Untersicht sichtbar: Blick mind. 55 Grad steil nach oben (V3-Kasten 1,6 mm tief / 2 mm hoch -> Untersicht > Stirn im Bild)
AUGE_M = 1.6
MODUS = dict(haube="profil", zeltdach_laterne="profil", traufkasten="untersicht")


def fotos_der_zone(J):
    """-> [(foto, kamera_xyz, blick, tiefe, px_je_m, f_px)] aus den Messeintraegen (nur Fotos mit Modellkanten)."""
    out = []
    for f, e in J.items():
        if not isinstance(e, dict) or not e.get("mk_px"): continue
        g = e.get("groesse") or {}; xyz = [r["xyz"] for r in (e.get("rot") or []) + (e.get("gelb") or []) + (e.get("flecken_fein") or []) if "xyz" in r]
        if not xyz or not g.get("tiefe_m") or not g.get("px_je_m"): continue
        P = np.mean(xyz, 0); b = np.asarray(e["blick"], float)
        out.append(dict(foto=f, C=P + b * g["tiefe_m"], blick=b, tiefe=float(g["tiefe_m"]), px_je_m=float(g["px_je_m"]), f_px=float(g["px_je_m"]) * float(g["tiefe_m"])))
    return out


def _geo(R, xy):
    M0 = np.asarray(R["mitte_utm"], float); xh = np.asarray(R["xhat_utm"], float); yh = np.asarray(R["yhat_utm"], float)
    la, lo = utm32_nach_geo(*(M0 + xy[0] * xh + xy[1] * yh)); return round(float(la), 6), round(float(lo), 6)


def _peilung(R, von, nach):
    """Kompass-Peilung (Grad, Nord = 0) vom Standort zum Ziel im Modellrahmen."""
    xh = np.asarray(R["xhat_utm"], float); yh = np.asarray(R["yhat_utm"], float); d = np.asarray(nach[:2]) - np.asarray(von[:2])
    u = d[0] * xh + d[1] * yh; return int(round(math.degrees(math.atan2(u[0], u[1])) % 360))


def _auftrag(R, nr, titel, warum, ziel, C, ref, soll_mpp, rat, extra):
    d = float(np.linalg.norm(C - ziel)); f = ref["f_px"]; ist_mpp = 1.0 / (f / d)
    zoom = round(max(1.0, ist_mpp / soll_mpp), 1); pg = _peilung(R, C, ziel); la, lo = _geo(R, C)
    a = dict(nr=nr, titel=titel, warum=warum, soll_mpp=round(soll_mpp, 4), fotos_bisher=extra.pop("fotos_bisher", 0), auto=True, ist_mpp=round(ist_mpp, 4),
             bestes_foto=ref["foto"], standort=[round(float(v), 1) for v in C], abstand_m=round(d, 1), zoom=zoom if zoom > 1.0 else None, rat=rat,
             peilung=pg, richtung=himmelsrichtung(pg), ziel_geo=list(_geo(R, ziel)), lat=la, lon=lo, ziel_xy=[round(float(ziel[0]), 1), round(float(ziel[1]), 1)])
    a.update(extra); return a


def profil(R, zone, J, nr0, soll_mpp=SOLL_MPP, n_richt=3):
    F = fotos_der_zone(J)
    if not F: return []
    ziel = np.mean([f["C"] - f["blick"] * f["tiefe"] for f in F], 0)
    dz = ziel[2] - AUGE_M; d_min = dz / math.tan(math.radians(PROFIL_GRAD))
    kand = []
    for f in sorted(F, key=lambda f: -f["px_je_m"]):
        h = f["C"][:2] - ziel[:2]; dh = float(np.linalg.norm(h))
        if dh < 1e-6: continue
        u = h / dh; d = max(dh, d_min); C = np.array([*(ziel[:2] + u * d), AUGE_M])
        kand.append((f, u, C, dh < d_min))
    wahl = []
    for f, u, C, zurueck in kand:   # Richtungen mit >= 60 Grad Abstand, beste Aufloesung zuerst
        if all(abs(math.degrees(math.atan2(u[0] * w[1][1] - u[1] * w[1][0], u @ w[1]))) >= 60 for w in wahl): wahl.append((f, u, C, zurueck))
        if len(wahl) == n_richt: break
    out = []
    for i, (f, u, C, zurueck) in enumerate(wahl):
        el = math.degrees(math.atan2(dz, float(np.linalg.norm(C[:2] - ziel[:2]))))
        rat = (f"Umriss der {zone} gegen den Himmel: fast waagrecht hinschauen (Hoehenwinkel {el:.0f} Grad), Bauteil formatfuellend heranzoomen, 3-5 Fotos und dazwischen je 1-2 m "
               f"zur Seite. " + (f"Standort liegt {np.linalg.norm(C[:2] - f['C'][:2]):.0f} m weiter zurueck als das Vorbild (dort zu steil) - falls verbaut: so weit zurueck wie moeglich, Richtung halten."
                                 if zurueck else "Gleicher Standort wie das Vorbild, nur naeher heranzoomen."))
        out.append(_auftrag(R, nr0 + i, f"Profil {zone} ({i + 1}/{len(wahl)})", "Bauart verlangt Drehprofil mit Ausschwung (Haube) bzw. Knick; die vorhandenen Fotos "
                            "trennen Haube und Kegel nicht (Pruefsatz 30.11.). Ein Schattenriss aus mehreren Richtungen zeigt das Profil direkt.",
                            ziel, C, f, soll_mpp, rat, dict(bauart="profil", zone=zone, hoehenwinkel_grad=round(el, 1), fotos_bisher=len(F))))
    return out


def untersicht(R, zone, J, mesh_m, nr0, soll_mpp=SOLL_MPP):
    """je Seite des Traufkastens (Rechteck um den Grundriss): steiler Blick von unten von aussen."""
    import trimesh
    F = fotos_der_zone(J)
    if not F: return []
    V = mesh_m.vertices; TF, ext = trimesh.bounds.oriented_bounds_2D(V[:, :2]); W = np.asarray(TF[:2, :2]); c0 = -TF[:2, :2].T @ TF[:2, 2]
    z_tr = float(np.percentile(V[:, 2], 5)); dz = z_tr - AUGE_M; d = dz / math.tan(math.radians(UNTEN_GRAD))
    out = []; nr = nr0
    for ax in (0, 1):
        for sg in (1, -1):
            e = sg * W[ax]; mitte = np.array([*(c0 + e * ext[ax] / 2), z_tr]); nm = f"{'uv'[ax]}{'+' if sg > 0 else '-'}"
            seite = [f for f in F if (f["blick"][:2] @ e) > 0.3 * np.linalg.norm(f["blick"][:2] + 1e-9)]
            gut = [f for f in seite if math.degrees(math.asin(min(1.0, -f["blick"][2]))) >= UNTEN_GRAD and 1.0 / f["px_je_m"] <= soll_mpp]
            if gut:
                out.append(dict(nr=None, zone=zone, seite_rahmen=nm, belegt=True, bestes_foto=max(gut, key=lambda f: f["px_je_m"])["foto"])); continue
            ref = max(seite or F, key=lambda f: (-f["blick"][2], f["px_je_m"]))
            C = np.array([*(mitte[:2] + e * d), AUGE_M]); pg = _peilung(R, C, mitte)
            rat = (f"Unter der Traufe dieser Seite: {d:.0f} m vor der Wand stehen (vor der Seite nach {himmelsrichtung(_peilung(R, mitte, C))}), steil nach oben schauen "
                   f"(Hoehenwinkel {UNTEN_GRAD:.0f} Grad), Traufe quer im Bild, 3 Fotos: links, Mitte, rechts der Seite. Falls verbaut: so nah wie moeglich und steiler.")
            out.append(_auftrag(R, nr, f"Traufuntersicht Seite {nm}", "Bauart Traufkasten = geschlossener Kasten (Stirn + Untersicht); kein vorhandenes Foto sieht diese "
                                f"Seite steiler als {UNTEN_GRAD:.0f} Grad von unten mit {soll_mpp:.3f} m/px - offen oder geschlossen ist am Foto nicht zu entscheiden.",
                                mitte, C, ref, soll_mpp, rat, dict(bauart="untersicht", zone=zone, seite_rahmen=nm, hoehenwinkel_grad=UNTEN_GRAD,
                                                                  fotos_bisher=len(seite), seite_laenge_m=round(float(ext[1 - ax]), 1))))
            nr += 1
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("mess"); ap.add_argument("teile_dir"); ap.add_argument("aus")
    ap.add_argument("--zonen", nargs="*", default=["rund_rund0_dach", "traufkasten_z376-382"])
    a = ap.parse_args(argv)
    O = json.load(open(a.objekt)); R = O["rahmen"]; M = json.load(open(a.mess)); T = M.get("teile") or {}
    if O.get("zentrierung", "huelle") != "achse": raise SystemExit("nur zentrierung 'achse' (STL-mm * Massstab = Rahmen) unterstuetzt")
    auftr = []; belegt = []
    for z in a.zonen:
        b, beleg = BI.bauart_der_zone(z); md = MODUS.get(b)
        if md is None or z not in T: print(f"{z}: keine Bauart/keine Messung - uebersprungen"); continue
        nr0 = len([x for x in auftr if x.get("nr")]) + 1
        if md == "profil": neu = profil(R, z, T[z], nr0)
        else:
            import trimesh
            m = trimesh.load(os.path.join(a.teile_dir, z + ".stl"), force="mesh"); m.apply_scale(O.get("stl_massstab", 87) / 1000.0)
            neu = untersicht(R, z, T[z], m, nr0)
        for x in neu: (belegt if x.get("belegt") else auftr).append(x)
    E = dict(objekt=O.get("name", "?"), quelle=dict(werkzeug="tools/foto_auftrag_bauart.py", mess=a.mess, teile=a.teile_dir, soll_mpp=SOLL_MPP),
             auftraege=auftr, schon_belegt=belegt)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(E, open(a.aus, "w"), indent=1, ensure_ascii=False)
    for x in auftr: print(f"{x['nr']}. {x['titel']}: {x['lat']}, {x['lon']} Blick nach {x['richtung']} ({x['peilung']} Grad), {x['abstand_m']} m, Zoom {x['zoom']}")
    for x in belegt: print(f"belegt: {x['zone']} Seite {x['seite_rahmen']} durch {x['bestes_foto']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
