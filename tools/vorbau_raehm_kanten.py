#!/usr/bin/env python3
"""vorbau_raehm_kanten.py <objekt.json> <kanten_dir> [--aus audit/vorbau_raehm_kanten.json] [--bilder DIR] [--max_kam 80]
RAEHM-UNTERKANTE eines Vorbaus (Galerie/Erker mit Vordach) aus TRIANGULIERTEN waagrechten Fotokanten (11.12.2026, Abweichungsliste V3 Rang 3 'Nord-Vorbau
Oberteil: Rahmenbalken zu massig', Doku/projekt/kanten-messen/abweichungsliste_v3_1211.md).

Befund: bauteile.vorbauten_aus_json baute den Raehm von galerie.z_dach (Ebenen-Sweep 'Dach aus Gruppe dach', Schwabentor Nord 15,94) bis zur Sweep-Traufe
(16,34), darueber 0,20 m Luecke und die Vordach-Traufplatte (16,54..16,69) -> im Seitenbild ein ~0,75 m hohes dunkles Band, im Foto ~0,2 m. Die Kante 15,94
liegt in den Fotokanten an der WAND (w +0,26 = Oberkante Wandgemaelde), nicht an der Front: der Sweep verwechselte das Gemaelde-Ende mit dem Raehm.
Methode (OBERSTE REGEL: Gestalt nur aus Fotokanten): dieselbe Messung wie tools/traufband_kanten.py (wand_kanten: Kantenstaerke je (w, z) in jeder Kamera,
Konsens, Triangulation z + t_c w = b_c, Stuetze waagrechter Blicke) auf der Frontlinie des Vorbaus (Fassadenebene o, d, n der Gruppe, u-Bereich des Kastens),
Band galerie.z_dach - BAND_UNTER .. Vordach-Traufe + BAND_UEBER. Gewaehlt (raehm_waehlen): belegte Kante mit EINDEUTIGER Tiefe an der Front
(|w - Ausladung| <= RAEHM_W_TOL + 2 sw), mindestens MIN_KAM Kameras, z im Band unter der Vordach-Traufe; unter mehreren die mit den meisten Kameras.
Keine Kante -> 'raehm_unten' fehlt, der Bau bleibt beim Sweep-Wert (Beleg nennt es). Wolke/LoD2 spielen keine Rolle.
Ergebnis: audit/vorbau_raehm_kanten.json {fassaden: [{id, gruppe, raehm_unten, wahl, kanten, kameras, ...}]} -> bauteile.vorbauten_aus_json (Raehm und
Pfostenkopf ab raehm_unten, Raehm bis an die Vordach-Unterseite). Kettenstufe bauplan_vorbau_raehm (gesamtkette, nach bauplan_vordach_profil).
rc 0 = mindestens ein Raehm gemessen, 3 = nichts zu messen/kein Beleg, 2 = Eingabe fehlt.
Verwandt: tools/traufband_kanten.py (wand_kanten, gleiche Messung am Turm-Traufband), tools/vordach_profil.py (Traufe/Anschluss des Vordachs),
tools/ebenen_masse.py (Kasten/Holm/Pfosten der Galerie), tools/test_vorbau_raehm_kanten.py.
"""
import sys, os, json, argparse, time
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import traufband_kanten as TK

BAND_UNTER = 0.8      # m unter galerie.z_dach beginnt das Suchband (Sweep-Wert kann zu tief ODER zu hoch liegen; 0,8 > groesster Sweep-Fehler 0,55 Schwabentor) (Register)
BAND_UEBER = 0.4      # m ueber der Vordach-Traufe endet das Band (Traufkante selbst im Band, Ziegel darueber nicht noetig) (Register)
RAEHM_W_TOL = 0.25    # m: Kante gehoert zur Front, wenn |w - Ausladung| <= 0,25 + 2 sw (wie bauteile.UMGANG_KANTE_W; Holzquerschnitt der Galerie 0,25) (Register)
W_VOR = 0.6           # m: Tiefenraster reicht bis Ausladung + 0,6 (Vordach-Ueberstand 0,25 + Rand) (Register)


def wand_linie(F, km, ww):
    """Frontlinie fuer traufband_kanten.wand_kanten: Wandebene der Fassade (w = 0 an der Wand ww), u-Bereich des Kantenkastens."""
    o = np.array(F["o"], float)[:2]; d = np.array(F["d"], float)[:2]; n = np.array(F["n"], float)[:2]
    Kb = km["kasten"]; u0, u1 = float(Kb["u0"]), float(Kb["u1"])
    return dict(o=o + d * u0 + n * ww, d=d, n=n, L=u1 - u0, seite=F.get("id", "?"))


def raehm_waehlen(kanten, aus, z_lo, z_hi, w_traufe=None, min_kam=TK.MIN_KAM, w_tol=RAEHM_W_TOL):
    """Raehm-Unterkante aus den triangulierten Kanten der Frontlinie. aus = Ausladung (w der Front gegen die Wand), z_lo..z_hi = Suchband
    (z_hi = Vordach-Traufe), w_traufe = Tiefe der Vordach-Traufkante (None = unbekannt). Regeln:
      - belegt, >= min_kam Kameras, z im Band;
      - FRONT: triangulierte Tiefe |w - aus| <= w_tol + 2 sw UND naeher an der Galeriefront als an der Vordach-Traufkante (sonst ist es die Traufe selbst:
        Schwabentor 16,63 / w 1,55 = Traufe, 0,25 vor der Front);
      - tiefe_mehrdeutig (Nebenspitzen im Konsens, z. B. eine Wandkante 0,1 m darunter) nur, wenn waagrechte Blicke die Kante sehen
        (traufband_kanten.stuetze_eintragen, TOR132-Regel wie bauteile.umgang_riegel_aus_kanten) - die Tiefe kommt dann aus der Triangulation je Kamera.
    Unter mehreren: meiste Kameras, dann tiefere. -> (kante oder None, kandidaten, grund)."""
    kand = []
    for k in kanten or []:
        if not k.get("belegt") or "z" not in k or "w" not in k: continue
        if int(k.get("n_kam") or 0) < min_kam: continue
        if not (z_lo <= float(k["z"]) <= z_hi): continue
        w = float(k["w"])
        if abs(w - aus) > w_tol + 2 * float(k.get("sw") or 0.0): continue
        if w_traufe is not None and abs(w - w_traufe) <= abs(w - aus): continue
        if k.get("tiefe_mehrdeutig") and not (k.get("waagrecht") or {}).get("gesehen"): continue
        kand.append(k)
    if not kand:
        return None, [], (f"keine belegte Frontkante (|w - {aus:.2f}| <= {w_tol:.2f} + 2 sw, naeher an der Front als an der Traufe"
                          f"{' %.2f' % w_traufe if w_traufe is not None else ''}, >= {min_kam} Kameras, mehrdeutige Tiefe nur mit waagrechtem Blick) in z {z_lo:.2f}..{z_hi:.2f}")
    best = sorted(kand, key=lambda k: (-int(k["n_kam"]), float(k["z"])))[0]
    return best, kand, f"{len(kand)} Frontkante(n); gewaehlt meiste Kameras ({best['n_kam']}), z {best['z']:.2f} w {best['w']:+.2f}"


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("kanten"); ap.add_argument("--aus"); ap.add_argument("--bilder")
    ap.add_argument("--max_kam", type=int, default=80); ap.add_argument("--max_px", type=int, default=2400)
    a = ap.parse_args(argv); t0 = time.time()
    od = os.path.dirname(os.path.abspath(a.objekt)); vj = os.path.join(od, "audit", "vorbauten_auto.json"); kj = os.path.join(a.kanten, "kam.json")
    if not (os.path.exists(vj) and os.path.exists(kj)): print("VORBAU-RAEHM: audit/vorbauten_auto.json oder kam.json fehlt - nichts gemessen"); return 2
    VP = {}; vpd = os.path.join(od, "audit", "vordach_profil.json")
    if os.path.exists(vpd):
        try: VP = {(e.get("id"), e.get("gruppe", 0)): e for e in json.load(open(vpd)).get("fassaden", []) if e.get("profil")}
        except Exception as ex: print(f"WARNUNG vordach_profil.json nicht lesbar ({type(ex).__name__}) - Traufe aus dem Sweep")
    K = TK.lade_kam(kj); bd = a.bilder or os.path.join(a.kanten, "zusatz", "bilder")
    G_cache = TK.GradientCache(); dev = TK.geraet(); erg = dict(werkzeug="vorbau_raehm_kanten.py", zeit=time.strftime("%Y-%m-%d %H:%M"), objekt=os.path.basename(od),
        schwellen=dict(BAND_UNTER=BAND_UNTER, BAND_UEBER=BAND_UEBER, RAEHM_W_TOL=RAEHM_W_TOL, W_VOR=W_VOR, MIN_KAM=TK.MIN_KAM), fassaden=[])
    n_ok = 0
    for F in json.load(open(vj)).get("fassaden", []):
        ww = float(F.get("w_wand", 0.0))
        for gi, g in enumerate(F.get("gruppen", [])):
            km = g.get("kanten_mass") or {}; G_ = g.get("galerie") or {}; V_ = G_.get("vordach") or {}
            if g.get("verworfen") or not km.get("kasten") or not G_.get("z_dach") or not V_: continue
            aus = float(km["ausladung"]); z_d = float(G_["z_dach"]); vp = VP.get((F.get("id"), gi))
            z_tr = float(vp["z_t"]) if vp else float(V_["z_traufe"])
            W = wand_linie(F, km, ww)
            zs = np.round(np.arange(z_d - BAND_UNTER, z_tr + BAND_UEBER + 1e-9, 0.025), 4); ws = np.round(np.arange(-0.3, aus + W_VOR + 1e-9, 0.05), 4)
            wd = TK.wand_kanten(W, K, bd, ws, zs, ub=(TK.RAND, 1 - TK.RAND), max_kam=a.max_kam, max_px=a.max_px, G_cache=G_cache, dev=dev, band="Raehmband")
            e = dict(id=F.get("id"), gruppe=gi, ausladung=aus, z_dach_sweep=z_d, z_traufe_vordach=z_tr, traufe_quelle="vordach_profil" if vp else "sweep",
                     band=[float(zs[0]), float(zs[-1])], kameras=wd.get("kameras"), kanten=wd.get("kanten"), kamera_liste=wd.get("kamera_liste"))
            if wd.get("fotoauftrag"): e.update(grund=wd["fotoauftrag"], fotoauftrag=wd["fotoauftrag"])
            else:
                b, kand, grund = raehm_waehlen(wd.get("kanten"), aus, z_d - BAND_UNTER, z_tr, w_traufe=(float(vp["w_t"]) - ww) if vp and vp.get("w_t") is not None else None)
                e.update(grund=grund, kandidaten=[dict(z=k["z"], w=k["w"], n_kam=k["n_kam"], vorzeichen=k.get("vorzeichen")) for k in kand])
                if b:
                    e.update(raehm_unten=round(float(b["z"]), 3), wahl=dict(z=b["z"], w=b["w"], sz=b.get("sz"), sw=b.get("sw"), n_kam=b["n_kam"], vorzeichen=b.get("vorzeichen")),
                             gestalt_quelle=__import__("gestalt_quelle").messung("vorbau_raehm_kanten", n_fotos=int(b["n_kam"]), fassade=F.get("id"), z=round(float(b["z"]), 3)))
                    n_ok += 1
            print(f"VORBAU-RAEHM {F.get('id')}/{gi}: {wd.get('kameras')} Kameras, Sweep z_dach {z_d:.2f}, Vordach-Traufe {z_tr:.2f} -> "
                  + (f"Raehm-Unterkante z {e['raehm_unten']:.2f} ({e['grund']})" if e.get("raehm_unten") is not None else f"KEIN Fotobeleg: {e['grund']}"), flush=True)
            erg["fassaden"].append(e)
    erg["sek"] = round(time.time() - t0, 1)
    aus_p = a.aus or os.path.join(od, "audit", "vorbau_raehm_kanten.json"); json.dump(erg, open(aus_p, "w"), indent=1, ensure_ascii=False)
    print("->", aus_p, erg["sek"], "s")
    return 0 if n_ok else 3


if __name__ == "__main__":
    sys.exit(main())
