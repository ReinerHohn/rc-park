#!/usr/bin/env python3
"""dicht_bildwahl.py <sparse_ein> <sparse_aus> - Bildauswahl fuer die dichte Wolke (Tiefenkarten = teuerster Schritt).
Lehre Schwabentor 2026-11-14 (Nutzer: 'koennen wir nicht weiter beschleunigen?'): ~580 Bilder, davon Fernansichten der Stadt und fast gleiche
Videobilder - jede Tiefenkarte kostet gleich viel, traegt am Objekt aber wenig bei. Regeln (allgemein, kein Objektwissen noetig):
  1. Objektmitte = Median der 3D-Punkte mit Spur >= 5 (meistgesehene Struktur).
  2. Objektkern = ZYLINDER: Punkte bis zum --kern-Perzentil des WAAGERECHTEN Abstands zur Lotachse durch die Mitte (jede Hoehe, auch Dach). Bild behalten, wenn es >= --min_kern Kernpunkte beobachtet
     und der Abstand <= --fern x Median-Abstand ist. (Erst 'Mitte im Bild' getestet: warf 66 von 178 alten Bildern weg, darunter Nahaufnahmen.)
  3. Videobilder ('<clip>__vf_NNN'): nur behalten, wenn sich die Kamera seit dem letzten behaltenen Bild >= --schritt x Median-Abstand
     bewegt oder >= --winkel Grad gedreht hat.
Abgewaehlte Bilder werden im Ausgabemodell abgemeldet (Frame deregistriert); die SfM selbst bleibt unveraendert. Bericht dicht_bildwahl.json.
"""
import sys, os, re, json, argparse
import numpy as np, pycolmap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ein"); ap.add_argument("aus")
    ap.add_argument("--fern", type=float, default=40.0); ap.add_argument("--max_bilder", type=int, default=0); ap.add_argument("--kern", type=float, default=80); ap.add_argument("--min_kern", type=int, default=60); ap.add_argument("--schritt", type=float, default=0.03); ap.add_argument("--winkel", type=float, default=4.0)
    ap.add_argument("--ohne", default="", help="Datei mit Bildnamen (eine je Zeile), die NICHT in die dichte Wolke duerfen - Konsens-Mapper: konsens_arbeit/unstabil.txt (19.11.2026)")
    ap.add_argument("--stufe1", action="store_true", help="OPTION (24.11.2026, nicht Standard bis gemessen): nach den Regeln nur den Sweet Spot aus tools/bildwert_stufen.py (Grenznutzen je Bild, "
                    "Schicht-/Seitenschutz) behalten; Stufe 2 steht in dicht_bildwahl.json (stufe2_namen) und <aus>/bildwert/stufe2.txt")
    ap.add_argument("--bilder", default="", help="Bildordner fuer die Schaerfe (nur mit --stufe1)"); ap.add_argument("--meter_je_einheit", type=float, default=0.0)
    a = ap.parse_args(); r = pycolmap.Reconstruction(a.ein)
    P = np.array([p.xyz for p in r.points3D.values() if p.track.length() >= 5]); mitte = np.median(P, 0)
    # OBJEKT = ZYLINDER um die Lotachse durch die Mitte (15.11.2026, Nutzer: "kein Spezialfall von oben - Bilder, die das Objekt zeigen, sollen in die Wolke").
    # Vorher Kugel um die Mitte: das Dach lag ausserhalb, Drohnen-/Hangbilder sahen 0 "Kernpunkte" und flogen raus (20 von 22 hohen Kameras, Dach ohne Punkte).
    # Lot = Normale der Kameraebene (Kern der Kameras), Radius = --kern-Perzentil des WAAGERECHTEN Abstands; die Hoehe ist frei.
    Cc = np.array([np.asarray(r.images[i].projection_center()) for i in r.reg_image_ids()]); cmed = np.median(Cc, 0); dk = np.linalg.norm(Cc - cmed, axis=1); kk = dk <= np.percentile(dk, 70)
    up = np.linalg.svd(Cc[kk] - Cc[kk].mean(0))[2][2]
    # 19.11.2026 (Martinstor mit Drohnenclips): Kamerazentren nicht in einer Ebene -> Ebenennormale 87 Grad neben dem Lot, der Objekt-Zylinder lag quer. Lot aus dem Kamerablick
    # (Bild-x-Achsen liegen waagerecht), wenn er der Kameraebene um > 15 Grad widerspricht und >= 50 % der Kameras ihn stuetzen (gleiche Regel wie tools/sfm_lod2_ausrichten.py).
    Xa = np.array([np.asarray(r.images[i].cam_from_world().rotation.matrix())[0] for i in r.reg_image_ids()]); inl = np.ones(len(Xa), bool)
    for _ in range(5):
        ub = np.linalg.svd(Xa[inl], full_matrices=False)[2][2]; inl = np.abs(Xa @ ub) < np.sin(np.radians(15))
        if inl.sum() < 8: break
    if inl.sum() >= 8 and inl.mean() >= 0.5 and np.degrees(np.arccos(min(1.0, abs(float(up @ ub))))) > 15:
        print(f"ACHTUNG LOT (Bildwahl): Kameraebene und Kamerablick widersprechen sich um {np.degrees(np.arccos(min(1.0, abs(float(up @ ub))))):.0f} Grad - es gilt das Lot aus dem Kamerablick"); up = ub
    hor = lambda X: np.linalg.norm((X - mitte) - np.outer((X - mitte) @ up, up), axis=1)
    rk = np.percentile(hor(P), a.kern); ids = np.array(list(r.points3D.keys())); XYZ = np.array([r.points3D[i].xyz for i in ids]); kern = set(ids[hor(XYZ) <= rk].tolist())
    info = {}
    for iid in r.reg_image_ids():
        im = r.images[iid]; C = np.asarray(im.projection_center()); R = np.asarray(im.cam_from_world().rotation.matrix())
        nk = sum(1 for p2 in im.points2D if p2.has_point3D() and p2.point3D_id in kern)
        info[iid] = dict(name=im.name, C=C, d=float(np.linalg.norm(C - mitte)), blick=R[2], drin=bool(nk >= a.min_kern), kernpunkte=nk)
    dmed = float(np.median([v["d"] for v in info.values()])); behalten = {i for i, v in info.items() if v["drin"] and v["d"] <= a.fern * dmed}   # --fern jetzt 40 (nur noch Schutz gegen Ausreisserkameras): wer genug Objektpunkte sieht, zeigt das Objekt
    ohne = set(l.strip() for l in open(a.ohne) if l.strip()) if a.ohne and os.path.isfile(a.ohne) else set()      # unstabile Kameras des Konsens-Mappers: als Kamera brauchbar, aber ihre Tiefenkarten
    weg_ohne = {i for i in behalten if info[i]["name"] in ohne}; behalten -= weg_ohne                           # setzten am Martinstor eine Haeuserzeile schief und zu gross in die Wolke (Nutzer 19.11.)
    if ohne: print(f"Bildwahl: {len(weg_ohne)} unstabile Kameras nicht in die dichte Wolke ({len(ohne)} auf der Liste {a.ohne})")
    clips = {}
    for i in behalten:
        m = re.match(r"(.+)__vf_(\d+)\.", info[i]["name"])
        if m: clips.setdefault(m.group(1), []).append((int(m.group(2)), i))
    weg_video = 0
    for k, L in clips.items():
        letzt = None
        for _, i in sorted(L):
            v = info[i]
            if letzt is not None:
                w = np.degrees(np.arccos(np.clip(v["blick"] @ letzt["blick"], -1, 1)))
                if np.linalg.norm(v["C"] - letzt["C"]) < a.schritt * dmed and w < a.winkel: behalten.discard(i); weg_video += 1; continue
            letzt = v
    # OBERGRENZE nach Platz (18.11.2026, Kaufhaus gk2: 867 Bilder -> 14 GB Tiefenkarten nach 758 Bildern, Datenplatte voll; ~18,5 MB/Bild bei 1600 px + Fusion):
    # --max_bilder 0 = automatisch: die Haelfte des freien Platzes im Zielordner / 20 MB, begrenzt auf 150..600. Auswahl per Fernster-Punkt-Folge ueber
    # Kameraort (in Median-Abstaenden) + Blickrichtung, Start beim Bild mit den meisten Kernpunkten -> Abdeckung bleibt, Doppelte fallen zuerst.
    weg_platz = 0; mx = a.max_bilder
    if mx <= 0:
        sv = os.statvfs(os.path.dirname(os.path.abspath(a.aus)) if not os.path.isdir(a.aus) else a.aus); frei_gb = sv.f_bavail * sv.f_frsize / 1e9
        mx = int(min(600, max(150, frei_gb * 1000 * 0.5 / 20)))
    if len(behalten) > mx:
        ids_ = sorted(behalten); F = np.array([np.concatenate([info[i]["C"] / dmed, info[i]["blick"]]) for i in ids_])
        wahl = [int(np.argmax([info[i]["kernpunkte"] for i in ids_]))]; dmin = np.linalg.norm(F - F[wahl[0]], axis=1)
        while len(wahl) < mx: j = int(np.argmax(dmin)); wahl.append(j); dmin = np.minimum(dmin, np.linalg.norm(F - F[j], axis=1))
        neu_b = {ids_[j] for j in wahl}; weg_platz = len(behalten) - len(neu_b); behalten = neu_b
    stufe2 = []; bw_info = None
    if a.stufe1 and len(behalten) >= 8:
        import bildwert_stufen as BW
        rs = pycolmap.Reconstruction(a.ein); BW.massstab_setzen(rs, a.meter_je_einheit)          # Kopie: das geschriebene Modell bleibt im SfM-Rahmen
        namen_b = {info[i]["name"] for i in behalten}; cams = BW.kameras(rs, namen_b)
        sch_, n_s = BW.schaerfe(a.bilder, [c["name"] for c in cams]) if a.bilder else ({}, 0)
        A = BW.rechnen(rs, cams, None, None, sch_); bw_info = BW.bericht(cams, A, os.path.join(a.aus, "bildwert"), n_s)
        s1 = {x["name"] for x in bw_info["rang"] if x["stufe"] == 1}; stufe2 = sorted(namen_b - s1); behalten = {i for i in behalten if info[i]["name"] in s1}
        print(f"Bildwahl STUFE 1: {len(behalten)} von {len(namen_b)} Bildern (Stufe 2: {len(stufe2)}), gut gesehene Zellen {bw_info['stufe1']['anteil']:.1%} der Vollmenge", flush=True)
    for i in info:
        if i not in behalten: r.deregister_frame(r.images[i].frame_id)
    os.makedirs(a.aus, exist_ok=True); r.write(a.aus)
    erg = dict(registriert=len(info), behalten=len(behalten), weg_zu_wenig_kern=sum(not v["drin"] for v in info.values()),
               weg_zu_fern=sum(v["drin"] and v["d"] > a.fern * dmed for v in info.values()), weg_video_doppelt=weg_video, weg_platz=weg_platz, max_bilder=mx, median_abstand=dmed)
    if a.stufe1: erg.update(stufe1=bool(bw_info), stufe1_anteil=(bw_info or {}).get("stufe1", {}).get("anteil"), weg_stufe2=len(stufe2))   # weg_* = benannter Verlust fuer tools/verlustbilanz.py
    json.dump(dict(erg, behalten_namen=sorted(info[i]["name"] for i in behalten), stufe2_namen=stufe2), open(os.path.join(a.aus, "dicht_bildwahl.json"), "w"), indent=1)
    print("Bildwahl dicht:", erg, flush=True)


if __name__ == "__main__":
    main()
