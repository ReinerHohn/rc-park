#!/usr/bin/env python3
"""kamera_baender.py - KAMERAWAHL JE HOEHENBAND fuer Wandbilder/Einzelfoto-Orthos + Zaehlung "Fotos je Hoehenband" (ABW106, 06.12.2026).

ANLASS (KET105/ABW105, Schwabentor-1122 Ost f02): fassade_ortho.py waehlte je Fassade die --max-fotos (40) besten Kameras nach
EINER Zahl ueber die GANZE Wand: Anteil gesehener Stichprobe / Meter je Pixel. Eine Kamera, die nur das obere Drittel scharf sieht
(Gesims z ~27,5, Lichtschlitz z 29-31), hat einen kleinen Anteil und verliert gegen jede Kamera, die den Sockel sieht - auch wenn
der Sockel schon 30 Fotos hat. Folge f02: 28 Einzelorthos, nur 8 decken z 27,5; der Kappa-Messweg (linien_bauteile) sah die Kante
"unbestimmt" -> Fotoauftrag/Messluecke, obwohl 76 von 100 Zonenkameras sie im Bild haben. KLASSE: globale Rangfolge ueber eine
ungleich belegte Flaeche verhungert die duenn belegten Teilbereiche (gleiches Muster wie Zonen-Kamerawahl 25.11. in ebenen_bauplan).

REGEL (generisch, keine Werte je Wand): die alte globale Wahl (max_fotos) bleibt ganz erhalten (kein Band verliert ein Foto); die Wand
wird in Hoehenbaender BAND_M geteilt und reihum erhaelt jedes Band mit weniger als MIN_JE_BAND sehenden Kameras seine naechstbeste
(Band-Rang = Anteil gesehener Bandproben / Meter je Pixel im Band) als ZUSATZ, bis alle Baender genug haben, die Kandidaten
erschoepft sind oder max_fotos // 2 Zusatzkameras vergeben sind (laut 'KNAPP' im Bericht). "Sieht das Band" = mindestens
SICHT_MIN der Bandproben im Bild, vor der Kamera, Blickwinkel/Aufloesung wie die Zellrechnung (ohne Verdeckung - die prueft
danach die Zellrechnung je Zelle).

AUFLOESUNG JE BAND (band_grenzen, nach der ersten Messung 06.12.): die Kandidaten je Band waren schon alle gewaehlt - bei fein --max-mpp 0,02 sehen
das obere Drittel nur 2-4 Kameras scharf genug. Ein Band mit < MIN_JE_BAND Kameras unter --max-mpp bekommt die Grenze, unter der MIN_JE_BAND Kameras es sehen
(hoechstens MPP_LOCKER x --max-mpp); die Zellrechnung in fassade_ortho nutzt diese Grenze je Zeile, das Gewicht je Zelle bleibt cos/mpp (scharf vor grob).

Zaehlung (CLI 'messen'): Einzelfoto-Orthos je Wand und Band mit Daten (wandbild_daten.hat_daten) auf >= ANTEIL_ORTHO der
Wandzellen (polys_uz) des Bandes -> Tabelle vorher/nachher je Wand (alle Waende, andere duerfen nicht schlechter werden).

  kamera_baender.py messen <ortho-ordner mit fassaden.json> [--band 3] [--nur f00,f01] [--json AUS]
Test: tools/test_kamera_baender.py. Verwandt: tools/fassade_ortho.py (Verbraucher: wahl), tools/wandlage_fotokanten.py (Anzug der
Messflaeche je Hoehe), tools/linien_bauteile.py fotos_je_kante (Messluecke-Meldung). Vorlaeufer: fassade_ortho.wahl (global, 16.11.2026).
"""
import os, sys, json, glob, argparse
import numpy as np

BAND_M = 3.0          # Hoehe eines Bandes (m). ANNAHME 06.12.: ~ Geschosshoehe / Bauteilhoehe (Gesims+Fries 1-2 m); 37-m-Turm -> 13 Baender
MIN_JE_BAND = 8       # sehende Kameras je Band (Kappa-Messweg braucht >= MIN_FOTOS 3 einige Einzelorthos nach Verdeckung/Ausrichtung)
SICHT_MIN = 0.25      # Anteil der Bandproben im Bild, ab dem eine Kamera das Band "sieht" (ANNAHME 06.12.: ein Viertel = Teilblick reicht fuer Kanten)
MPP_LOCKER = 3.0      # Aufloesungsgrenze eines duennen Bandes hoechstens 3 x --max-mpp (fein 0,02 -> 0,06 = Standard des groben Wandbilds der Kette)
ANTEIL_ORTHO = 0.25   # Zaehlung: Einzelortho deckt ein Band, wenn es auf diesem Anteil der Wandzellen des Bandes Daten hat


def baender(z, band_m=BAND_M):
    """Bandnummer je Probe (ganzzahlig, Band b = [b*band_m, (b+1)*band_m))."""
    return np.floor(np.asarray(z, float) / band_m).astype(int)


def _baender_liste(bb, innen):
    """Baender mit nennenswertem Wandanteil: >= 1/4 Bandhoehe gemessen an den Proben (Randsplitter wie z -0,03..0 = eigenes Band zaehlen nicht)."""
    b_, n_ = np.unique(bb[innen], return_counts=True)
    if not len(b_): return []
    ref = float(np.median(n_)); return [int(b) for b, n in zip(b_, n_) if n >= 0.25 * ref]


def band_wahl(sicht, mpp, z, max_fotos, global_rang, band_m=BAND_M, min_je_band=MIN_JE_BAND, sicht_min=SICHT_MIN, innen=None, zusatz_max=None):
    """sicht: {name: bool[N]} (Probe im Bild + Winkel + Aufloesung), mpp: {name: float[N]}, z: Hoehe je Probe, global_rang: Namen in alter Reihenfolge.
    innen: bool[N] Proben auf der Wand (Polygon) - nur diese zaehlen fuer die Baender (Standard alle).
    Ergebnis ist eine OBERMENGE der alten Wahl (global_rang[:max_fotos]) -> kein Band verliert Fotos; Zusatzkameras hoechstens zusatz_max (Standard max_fotos // 2).
    -> (gewaehlt: set, bericht: dict mit je Band kandidaten/gewaehlt/global_allein)."""
    z = np.asarray(z, float); innen = np.ones(len(z), bool) if innen is None else np.asarray(innen, bool); bb = baender(z, band_m)
    B = _baender_liste(bb, innen); rang_b = {}; sieht_b = {}
    for b in B:
        m = innen & (bb == b); r = []
        for nr, ok in sicht.items():
            okb = ok[m]
            if okb.mean() < sicht_min or okb.sum() < 3: continue
            r.append((float(okb.mean()) / max(float(np.median(mpp[nr][m][okb])), 1e-6), nr))
        r.sort(reverse=True); rang_b[b] = [nr for _, nr in r]; sieht_b[b] = set(rang_b[b])
    gew = list(global_rang[:max_fotos]); n_glob = len(gew); grenze = n_glob + max(0, int(zusatz_max if zusatz_max is not None else max_fotos // 2))
    for k in range(1, min_je_band + 1):                                  # reihum: Runde k gibt jedem Band mit < k sehenden Gewaehlten seinen naechsten Kandidaten
        for b in B:
            if len(gew) >= grenze: break
            if sum(nr in sieht_b[b] for nr in gew) >= k: continue
            nx = next((nr for nr in rang_b[b] if nr not in gew), None)
            if nx is not None: gew.append(nx)
    ber = dict(band_m=band_m, min_je_band=min_je_band, global_n=n_glob, zusatz=len(gew) - n_glob, zusatz_grenze=grenze - n_glob, gesamt=len(gew),
               baender=[dict(z0=round(b * band_m, 2), z1=round((b + 1) * band_m, 2), kandidaten=len(rang_b[b]), gewaehlt=sum(nr in sieht_b[b] for nr in gew),
                             global_allein=sum(nr in sieht_b[b] for nr in global_rang[:max_fotos])) for b in B])
    ber["knapp"] = [x["z0"] for x in ber["baender"] if x["gewaehlt"] < min(min_je_band, x["kandidaten"])]
    return set(gew), ber


def band_grenzen(geo, mpp, z, max_mpp, band_m=BAND_M, min_je_band=MIN_JE_BAND, sicht_min=SICHT_MIN, locker=MPP_LOCKER, innen=None):
    """06.12.2026 ABW106 AUFLOESUNG JE HOEHENBAND (Messung Schwabentor-1122, fein --max-mpp 0,02: Kandidaten je Band f03 z 27-37 nur 2-4, f02 z 36 17 - die
    globale Kamerawahl nahm sie ohnehin alle; die Luecke ist die feste Aufloesungsgrenze, nicht die Rangfolge). geo: {name: bool[N]} Probe im Bild/Winkel OHNE
    Aufloesungsgrenze, mpp: {name: float[N]}. Je Band: sehen unter max_mpp >= min_je_band Kameras -> Grenze max_mpp (unveraendert); sonst die Grenze, unter der
    min_je_band Kameras das Band sehen (Band-Median mpp), hoechstens locker x max_mpp. -> (b_min, Grenzen-Feld | None wenn kein Band gelockert, band_m, max_mpp)."""
    z = np.asarray(z, float); innen = np.ones(len(z), bool) if innen is None else np.asarray(innen, bool); bb = baender(z, band_m)
    B = _baender_liste(bb, innen)
    if not B: return (0, None, band_m, max_mpp)
    lim = np.full(B[-1] - B[0] + 1, float(max_mpp)); gel = False
    for b in B:
        m = innen & (bb == b); med = []
        for nr, g in geo.items():
            gb = g[m]
            if gb.mean() >= sicht_min and gb.sum() >= 3: med.append(float(np.median(mpp[nr][m][gb])))
        med.sort(); n_ok = sum(x < max_mpp for x in med)
        if n_ok >= min_je_band or not med: continue
        k = min(min_je_band, len(med)) - 1; neu = min(med[k] * 1.001, locker * max_mpp)
        if neu > max_mpp: lim[b - B[0]] = neu; gel = True
    return (B[0], lim if gel else None, band_m, max_mpp)


def grenze_bei(L, z):
    """Aufloesungsgrenze (m/px) je Hoehe z aus band_grenzen."""
    b0, lim, band_m, max_mpp = L
    if lim is None: return np.full(np.shape(z), float(max_mpp))
    return lim[np.clip(baender(z, band_m) - b0, 0, len(lim) - 1)]


def grenzen_bericht(L):
    b0, lim, band_m, max_mpp = L
    return {} if lim is None else {round((b0 + i) * band_m, 1): round(float(x), 4) for i, x in enumerate(lim) if x > max_mpp}


def wand_maske(F):
    """Wandzellen (polys_uz) im Raster der Fassade -> bool[nz, nu]."""
    import cv2
    r = F["raster"]; mp = np.zeros((r["nz"], r["nu"]), np.uint8)
    for poly in F.get("polys_uz") or []:
        cv2.fillPoly(mp, [np.array([[(u - r["u0"]) / r["zelle"], (r["z1"] - z) / r["zelle"]] for u, z in poly], np.int32)], 1)
    return mp > 0


def messen(ortho_dir, band_m=BAND_M, nur=None, anteil=ANTEIL_ORTHO):
    """Einzelorthos je Wand und Hoehenband zaehlen. -> {fid: dict(fotos, baender=[dict(z0, z1, orthos)])}."""
    import cv2, wandbild_daten as WD
    FJ = json.load(open(os.path.join(ortho_dir, "fassaden.json"))); out = {}
    for F in FJ["fassaden"]:
        fid = F.get("id")
        if nur and fid not in nur: continue
        ed = os.path.join(ortho_dir, f"ortho_{fid}_einzeln"); pngs = sorted(glob.glob(os.path.join(ed, "*.png")))
        r = F["raster"]; zz = r["z1"] - (np.arange(r["nz"]) + 0.5) * r["zelle"]; bb = baender(zz, band_m); W = wand_maske(F)
        B = sorted(b for b in set(bb.tolist()) if W[bb == b].any()); cnt = {b: 0 for b in B}; je = {}
        for p in pngs:
            im = cv2.imread(p)
            if im is None or im.shape[:2] != W.shape: continue
            D = WD.hat_daten(im) & W; je_b = []
            for b in B:
                n_w = int(W[bb == b].sum()); a = float(D[bb == b].sum()) / max(n_w, 1)
                if a >= anteil: cnt[b] += 1; je_b.append(round(b * band_m, 1))
            je[os.path.splitext(os.path.basename(p))[0]] = je_b
        out[fid] = dict(fotos=len(pngs), baender=[dict(z0=round(b * band_m, 1), z1=round((b + 1) * band_m, 1), orthos=cnt[b]) for b in B], je_foto=je)
    return out


def zeile(fid, M):
    return f"{fid}: {M['fotos']:3d} Einzelorthos; je Band (z0:Anzahl) " + " ".join(f"{x['z0']:.0f}:{x['orthos']}" for x in M["baender"])


def main(argv=None):
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("messen"); m.add_argument("ortho"); m.add_argument("--band", type=float, default=BAND_M); m.add_argument("--nur", default=""); m.add_argument("--json", default="")
    a = ap.parse_args(argv)
    if a.cmd == "messen":
        R = messen(a.ortho, a.band, set(a.nur.split(",")) if a.nur else None)
        for fid, M in R.items(): print(zeile(fid, M))
        if a.json: json.dump(R, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.exit(main())
