#!/usr/bin/env python3
"""galerie_punkte.py - GALERIE-MASSE ALS PUNKTE AUS GUTEN FOTOS (V3-Rezept Schritt 1, 29.11.2026, Nutzer: "nutzen wir das jetzt endlich auch mal?").

Warum: Die Kette baute die Holzgalerie Nord des Schwabentors als geschlossenen Kasten ohne Streben (Stand 032940, neben_detail_vorbau_f00.jpg), obwohl das
Foto 113130 sechs Kopfstreben unter dem Boden und drei Pfosten zeigt. Die Streben-Zahl stand nur als Nebenbefund im Ebenen-Sweep (vorbauten_bauplan.galerie_messen,
'5 starke dunkle Linien', ein Wandbild aus ALLEN Fotos gemittelt) und ging nicht in den Bau. Der Handstand schwab_v3 zaehlte am guten Foto und baute
bauteile.Wand.galerie. Dieses Werkzeug macht den Zaehl- und Messschritt automatisch, je Foto, mit Mehrheit.
Verwandt: tools/ebenen_masse.py (Kasten/Ausladung/Pfosten aus triangulierten Fotokanten - bleibt Quelle der Hoehen), tools/vorbauten_bauplan.py (galerie_messen:
Streben im gemittelten Wandbild), tools/holz_tiefe.py (Pfosten-Silhouette je Foto), tools/vordach_profil.py (Fotowahl/Kamera-Projektion), tools/foto_zaehlung.py (Handzaehlung).
Schritte:
  1. GUTE FOTOS (Schwellen unten, Register tools/schwellen_register.json): Kamera vor der Fassade, Galerie ganz im Bild, frontal (Blick-Kosinus >= BLICK_MIN),
     nah (Bodenpixel <= GSD_MAX m), scharf (Laplace-Streuung im entzerrten Streifen >= SCHAERFE_REL x Median der Kandidaten), frei laut Stoermaske
     (tools/foto_stoermaske.py Rohmaske, Anteil frei im Streifen >= FREI_MIN; ohne Maske zaehlt das Foto, Beleg 'ohne Maske'); je Standort (STANDORT_M) ein Foto.
  2. Je Foto ein ENTZERRTER STREIFEN unter dem Galerieboden (Ebene in halber Ausladung, 2 cm/Pixel, SfM-Kamera aus kanten/kam.json mit k1): Spaltenprofil der
     Helligkeit gegen den hellen Hintergrund (laufendes Quantil) -> dunkle Senken = Streben (Breite 0,05-0,5 m, Abstand >= ABSTAND_MIN) -> Zahl + u je Strebe.
     Gleiches Verfahren im Band zwischen Holm und Traufe -> Pfostenzahl (nur Bericht + Abgleich; Pfostenlage kommt aus Kanten/Silhouette).
     Strebenfuss: auf der WANDEBENE je gefundener Strebe die unterste dunkle Zeile -> z_fuss.
  3. MEHRHEIT: Anzahl = haeufigste Zahl (>= MIN_FOTOS Fotos UND >= Haelfte der guten Fotos einig), u je Strebe = Median der einigen Fotos, Streuung = MAD.
Ausgabe audit/galerie_punkte.json {fassaden: [{id, gruppe, streben: {anzahl, u, mad, z_fuss, fotos, einig}, pfosten: {...}, je_foto: [...]}]} und
audit/galerie_punkte.jpg (Streifen je Foto mit Marken). Gelesen von bauteile.vorbauten_aus_json (Baustein Wand.galerie, Kasten-Zweig).
  python3 -I tools/galerie_punkte.py modelle/<obj>/objekt.json <kanten-ordner> [--fotos DIR] [--stoermaske DIR] [--aus JSON] [--min_fotos 3]
Exit 0 = mindestens eine Galerie mit einiger Strebenzahl, 3 = keine Galerie / keine Einigkeit (kein Fehler, Bau ohne Streben wie bisher), 2 = Eingabe fehlt.
Kettenstufe 'bauplan_galerie_punkte' (gesamtkette.py nach bauplan_vordach_profil). Test: tools/test_galerie_punkte.py (synthetisch, Sekunden)."""
import os, sys, json, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__))
# Schwellen (Register tools/schwellen_register.json, Klasse B = Bild-/Auswahlschwellen, keine Gestalt)
BLICK_MIN = 0.80        # cos(Blick zur Wandnormale): >= 37 Grad Schraege fallen weg (Streben verdecken sich gegenseitig)
GSD_MAX = 0.03          # m je Originalpixel an der Galerie: groeber = Strebe (0,15-0,25 m) < 6 px
SCHAERFE_REL = 0.5      # Laplace-Streuung >= 0,5 x Median der Kandidaten (Bewegungsunschaerfe/Fokus aussortieren)
FREI_MIN = 0.85         # Anteil Pixel im Streifen, die die Stoermaske freigibt
STANDORT_M = 1.0        # je Kamerastandort ein Foto (Serienbilder zaehlen nicht doppelt)
ABSTAND_MIN = 0.6       # m, kleinster Abstand zweier Streben/Pfosten (halber Gefachabstand 1,2-1,6 m am Schwabentor; Doppelkanten einer Strebe < 0,3 m)
SENKE_MIN = 0.12        # relative Abdunklung gegen den Hintergrund, ab der eine Spalte 'dunkel' ist
PX = 0.02               # m je Streifenpixel
FUSS_MAD_MAX = 0.15     # m, Streuung (MAD) des Strebenfusses ueber die einigen Fotos, ab der der Fuss als 'nicht gemessen' gilt


def projizieren(K, X, k1=True):
    """Weltpunkte (N,3) -> Pixel (x, y) im ORIGINALFOTO (Rahmen K['W'] x K['H']) und Tiefe; k1 radial wie tools/vordach_profil.Foto.proj_roh."""
    R = np.array(K["Rn"], float); t = np.array(K["tn"], float); Xc = X @ R.T + t; d = Xc[:, 2]
    x = Xc[:, 0] / np.maximum(d, 0.3); y = Xc[:, 1] / np.maximum(d, 0.3)
    f = 1 + (float(K["params"][3]) if k1 and len(K.get("params", [])) > 3 else 0.0) * (x * x + y * y)
    return K["f"] * x * f + K["cx"], K["f"] * y * f + K["cy"], d


def streifen(bild, K, welt, u0, u1, z0, z1, w, px=PX):
    """Entzerrter Streifen auf der Ebene w = const (u0..u1, z0..z1, Zeile 0 = oben) aus einem Graubild beliebiger Aufloesung. -> (S, xs, ys) oder None."""
    import cv2
    uu = np.arange(u0, u1, px); zz = np.arange(z1, z0, -px)
    if len(uu) < 10 or len(zz) < 5: return None
    U, Z = np.meshgrid(uu, zz); P = np.stack([U.ravel(), Z.ravel(), np.full(U.size, w)], 1)
    x, y, d = projizieren(K, welt(P))
    if (d <= 1.0).any(): return None
    sj = bild.shape[1] / float(K["W"]); xs = (x * sj).reshape(U.shape).astype(np.float32); ys = (y * sj).reshape(U.shape).astype(np.float32)
    if xs.min() < 0 or ys.min() < 0 or xs.max() > bild.shape[1] - 1 or ys.max() > bild.shape[0] - 1: return None
    return cv2.remap(bild, xs, ys, cv2.INTER_LINEAR), xs, ys


def senken(S, px=PX, b_min=0.05, b_max=0.5, abstand=ABSTAND_MIN, senke=SENKE_MIN, fenster=1.6):
    """Dunkle senkrechte Stuecke (Streben/Pfosten) im Streifen S (Zeilen = z, Spalten = u): Spaltenmedian der Helligkeit, Hintergrund = laufendes 85-%-Quantil
    ueber 'fenster' m, Senke = 1 - Spalte/Hintergrund. Zusammenhaengende Laeufe ueber 'senke' mit Breite b_min..b_max, nach Tiefe sortiert, Abstand >= 'abstand'.
    -> Liste dict(i, breite, tiefe) mit i = Spaltenindex der Mitte (gewichtet)."""
    S = np.asarray(S, np.float32); col = np.median(S, axis=0); n = len(col); h = max(3, int(fenster / px / 2))
    bg = np.array([np.quantile(col[max(0, i - h):i + h + 1], 0.85) for i in range(n)]); r = 1.0 - col / np.maximum(bg, 1.0)
    an = r > senke; L = []; i = 0
    while i < n:
        if not an[i]: i += 1; continue
        e = i
        while e + 1 < n and an[e + 1]: e += 1
        b = (e - i + 1) * px
        if b_min <= b <= b_max:
            w_ = r[i:e + 1]; L.append(dict(i=float((np.arange(i, e + 1) * w_).sum() / w_.sum()), breite=round(b, 3), tiefe=float(w_.max())))
        i = e + 1
    L.sort(key=lambda s: -s["tiefe"]); gew = []
    for s in L:
        if all(abs(s["i"] - g["i"]) * px >= abstand for g in gew): gew.append(s)
    return sorted(gew, key=lambda s: s["i"])


def mehrheit(je, min_fotos=3):
    """je = Liste (foto, [u...]) -> dict(anzahl, u, mad, fotos, einig, zahlen) nach Mehrheit; None, wenn keine Zahl >= min_fotos und >= Haelfte der Fotos traegt."""
    if not je: return None
    zahlen = [len(u) for _, u in je]; werte, n_ = np.unique(zahlen, return_counts=True); k = int(np.argmax(n_)); anz = int(werte[k]); ein = int(n_[k])
    if anz < 1 or ein < min_fotos or ein < 0.5 * len(je): return dict(anzahl=None, einig=ein, fotos_gut=len(je), zahlen=zahlen)
    U = np.array([sorted(u) for _, u in je if len(u) == anz], float)
    med = np.median(U, 0); mad = np.median(np.abs(U - med), 0)
    return dict(anzahl=anz, u=[round(float(v), 3) for v in med], mad=[round(float(v), 3) for v in mad], einig=ein, fotos_gut=len(je), zahlen=zahlen,
                fotos=[f for f, u in je if len(u) == anz])


def fuss_z(S_wand, spalten, z_oben, px=PX, senke=SENKE_MIN):
    """Strebenfuss je Strebenspalte im Wandstreifen (Zeile 0 = z_oben): von oben abwaerts, solange die Spalte dunkler als die Zeile (Median) ist; Ende = erste
    helle Strecke >= 3 Zeilen. Reicht der dunkle Lauf bis zum Streifenrand (dunkles Mauerwerk darunter, kein Kontrast), zaehlt die Strebe nicht.
    -> z (Median ueber die Streben, >= 2 Streben) oder None."""
    # Bezug = MEDIAN der Zeile (nicht hohes Quantil): im hellen Putz ist die Strebe viel dunkler als der Median, im Mauerwerk darunter liegt sie im Median ->
    # Lauf endet an der Mauerkante (Kontrollbild 113130 29.11.: mit 85-%-Quantil lief der Lauf ins dunkle Mauerwerk, Fuss 8,60 statt ~9,2)
    S = np.asarray(S_wand, np.float32); bg = np.median(S, axis=1, keepdims=True); r = 1.0 - S / np.maximum(bg, 1.0); zs = []
    for c in spalten:
        c = int(round(c)); sp = r[:, max(0, c - 2):c + 3].mean(1) > senke; j = 0; hell = 0; letzte = None
        while j < len(sp):
            if sp[j]: letzte = j; hell = 0
            else:
                hell += 1
                if hell >= 3 and letzte is not None: break
            j += 1
        if letzte is not None and letzte >= 3 and j < len(sp): zs.append(z_oben - (letzte + 0.5) * px)
    return float(np.median(zs)) if len(zs) >= 2 else None


def messen(F, g, KA, fdir, maskdir=None, min_fotos=3, log=print, bilder=None):
    """Eine Galerie (Gruppe g der Fassade F aus vorbauten_auto.json) messen. -> dict oder None (keine Galerie)."""
    import cv2
    KM = g.get("kanten_mass") or {}; Kb = KM.get("kasten"); G = g.get("galerie") or {}
    if not (Kb and G): return None
    o = np.array(F["o"], float); d = np.array(F["d"], float); n = np.array(F["n"], float); ww = float(F.get("w_wand", 0.0))
    wf = ww + float(KM.get("ausladung", G.get("w", 0.8))); u0, u1, zu, zo = float(Kb["u0"]), float(Kb["u1"]), float(Kb["z_unten"]), float(Kb["z_oben"])
    welt = lambda P: np.stack([o[0] + P[:, 0] * d[0] + P[:, 2] * n[0], o[1] + P[:, 0] * d[1] + P[:, 2] * n[1], P[:, 1]], 1)
    zf_s = float(G.get("z_fuss") or zu - 1.0); zst0, zst1 = max(zf_s, zu - 1.2), zu - 0.10        # Strebenband unter dem Boden (Sweep-Fuss nur als Suchgrenze)
    zd = float(G.get("z_dach") or zo + 3.0); zpf0, zpf1 = zo + 0.4, zd - 0.4                       # Pfostenband zwischen Holm und Traufe
    wm = 0.5 * (ww + wf); box = np.array([[u, z, w] for u in (u0, u1) for z in (zst0, zd) for w in (ww, wf)])
    kand = []
    for nm, K in KA.items():
        p = os.path.join(fdir, nm)
        if not os.path.exists(p): continue
        C = np.array(K["C"], float); wC = float((C[:2] - o) @ n)
        if wC < wf + 2.0: continue
        x, y, dd = projizieren(K, welt(box))
        if (dd <= 1.0).any() or x.min() < 0 or y.min() < 0 or x.max() > K["W"] or y.max() > K["H"]: continue
        M = welt(np.array([[0.5 * (u0 + u1), 0.5 * (zst0 + zd), wf]]))[0]; v = M - C; blick = float(-(v[:2] @ n) / np.linalg.norm(v))
        gsd = float(np.linalg.norm(v) / K["f"])
        if blick < BLICK_MIN or gsd > GSD_MAX: continue
        kand.append(dict(foto=nm, K=K, C=C, blick=round(blick, 3), gsd=round(gsd, 4), pfad=p))
    kand.sort(key=lambda k: k["gsd"])
    for k in kand:
        im = cv2.imread(k["pfad"], cv2.IMREAD_GRAYSCALE)
        if im is None: continue
        r = streifen(im, k["K"], welt, u0, u1, zst0, zst1, wm); rp = streifen(im, k["K"], welt, u0, u1, zpf0, zpf1, wf - 0.1)
        rw = streifen(im, k["K"], welt, u0, u1, zst0 - 1.2, zst1, ww + 0.02)
        if r is None or rp is None: continue
        S, xs, ys = r; k["S"] = S; k["Sp"] = rp[0]; k["Sw"] = rw[0] if rw else None
        k["schaerfe"] = float(cv2.Laplacian(S, cv2.CV_32F).var())
        k["frei"] = None
        mp = os.path.join(maskdir, os.path.splitext(k["foto"])[0] + ".png") if maskdir else None
        if mp and os.path.exists(mp):
            m = cv2.imread(mp, 0)
            if m is not None:
                sj = m.shape[1] / float(im.shape[1]); k["frei"] = float((cv2.remap(m, xs * sj, ys * sj, cv2.INTER_NEAREST) > 127).mean())
    kand = [k for k in kand if "S" in k]
    if not kand: log("  keine Kandidatenfotos (frontal/nah/im Bild)"); return dict(id=F.get("id"), fotos_kandidaten=0)
    sm = float(np.median([k["schaerfe"] for k in kand])); gut = []
    for k in kand:
        grund = ("unscharf" if k["schaerfe"] < SCHAERFE_REL * sm else "verdeckt" if k["frei"] is not None and k["frei"] < FREI_MIN else
                 "Standort doppelt" if any(np.linalg.norm(k["C"] - g_["C"]) < STANDORT_M for g_ in gut) else "")
        k["grund"] = grund or "gut"
        if not grund: gut.append(k)
    je_s, je_p, zfs, je = [], [], [], []
    for k in gut:
        ss = senken(k["S"]); sp = senken(k["Sp"]); us = [u0 + s["i"] * PX for s in ss]; up = [u0 + s["i"] * PX for s in sp]
        je_s.append((k["foto"], us)); je_p.append((k["foto"], up))
        if k.get("Sw") is not None and ss:
            zf = fuss_z(k["Sw"], [s["i"] for s in ss], zst1)
            if zf is not None: zfs.append((k["foto"], zf))
        je.append(dict(foto=k["foto"], blick=k["blick"], gsd=k["gsd"], schaerfe=round(k["schaerfe"], 1), frei=None if k["frei"] is None else round(k["frei"], 3),
                       streben=len(us), streben_u=[round(v, 2) for v in us], pfosten=len(up), pfosten_u=[round(v, 2) for v in up]))
    st = mehrheit(je_s, min_fotos); pf = mehrheit(je_p, min_fotos)
    if st and st.get("anzahl"):
        zf_ = np.array([z for f, z in zfs if f in st["fotos"]], float)          # nur Fotos, die die Mehrheitszahl gesehen haben
        st["z_fuss_fotos"] = len(zf_); st["z_fuss"] = None
        if len(zf_) >= min_fotos:
            st["z_fuss_median"] = round(float(np.median(zf_)), 3); st["z_fuss_mad"] = round(float(np.median(np.abs(zf_ - np.median(zf_)))), 3)
            st["z_fuss"] = st["z_fuss_median"] if st["z_fuss_mad"] <= FUSS_MAD_MAX else None   # uneinig -> nicht gemessen (Bau nimmt den Sweep-Fuss, Beleg)
    log(f"  {len(kand)} Kandidaten, {len(gut)} gute Fotos; Streben {st}; Pfosten {pf}")
    if bilder is not None: bilder.extend([(F.get("id"), k, st) for k in gut[:6]])
    return dict(id=F.get("id"), u0=u0, u1=u1, z_band_streben=[round(zst0, 3), round(zst1, 3)], z_band_pfosten=[round(zpf0, 3), round(zpf1, 3)], w_streifen=round(wm, 3),
                fotos_kandidaten=len(kand), fotos_gut=len(gut), streben=st, pfosten=pf, je_foto=je,
                verworfen=[dict(foto=k["foto"], grund=k["grund"]) for k in kand if k["grund"] != "gut"],
                quelle="tools/galerie_punkte.py: entzerrte Streifen je gutem Foto (SfM-Kameras kanten/kam.json), Mehrheit + MAD")


def kontrollbild(pfad, bilder):
    import cv2
    zeilen = []
    for fid, k, st in bilder:
        S = cv2.cvtColor(np.clip(k["S"], 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
        for s in senken(k["S"]): c = int(round(s["i"])); cv2.line(S, (c, 0), (c, S.shape[0] - 1), (0, 0, 255), 2)
        cv2.putText(S, f"{fid} {k['foto'][:34]} {len(senken(k['S']))}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 255, 255), 1)
        zeilen.append(S)
    if not zeilen: return
    b = max(z.shape[1] for z in zeilen); zeilen = [cv2.copyMakeBorder(z, 0, 4, 0, b - z.shape[1], cv2.BORDER_CONSTANT, value=(255, 255, 255)) for z in zeilen]
    cv2.imwrite(pfad, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("kanten"); ap.add_argument("--fotos"); ap.add_argument("--stoermaske"); ap.add_argument("--aus")
    ap.add_argument("--min_fotos", type=int, default=3); a = ap.parse_args()
    od = os.path.dirname(os.path.abspath(a.objekt)); vj = os.path.join(od, "audit", "vorbauten_auto.json"); kj = os.path.join(a.kanten, "kam.json")
    if not (os.path.exists(vj) and os.path.exists(kj)): print("audit/vorbauten_auto.json oder kam.json fehlt"); return 2
    KA = json.load(open(kj))
    fdir = a.fotos or next((q_ for q_ in (os.path.join(a.kanten, "zusatz", "bilder"), os.path.join(os.path.dirname(os.path.abspath(a.kanten)), "fotos")) if os.path.isdir(q_)), "")
    obj = os.path.basename(od)
    if a.stoermaske: md = a.stoermaske
    else:
        sys.path.insert(0, T)
        try: import foto_stoermaske as FS; md = os.path.join(FS.CACHE, obj, FS.ROH)
        except Exception: md = None
    md = md if md and os.path.isdir(md) else None
    print(f"GALERIE-PUNKTE {obj}: Fotos {fdir}, Stoermaske {md or 'keine'}")
    aus = a.aus or os.path.join(od, "audit", "galerie_punkte.json"); E = []; B = []
    for F in json.load(open(vj)).get("fassaden", []):
        for gi, g in enumerate(F.get("gruppen", [])):
            if g.get("verworfen"): continue
            print(f"Fassade {F.get('id')} Gruppe {gi}:"); r = messen(F, g, KA, fdir, md, a.min_fotos, bilder=B)
            if r is None: print("  keine Galerie (kanten_mass.kasten / galerie fehlt)"); continue
            r["gruppe"] = gi; E.append(r)
    json.dump(dict(quelle="tools/galerie_punkte.py", stoermaske=md, fassaden=E), open(aus, "w"), indent=1, ensure_ascii=False)
    try: kontrollbild(aus[:-5] + ".jpg", B)
    except Exception as e: print("Kontrollbild:", type(e).__name__, e)
    ok = [e for e in E if (e.get("streben") or {}).get("anzahl")]
    for e in E: print(f"ERGEBNIS {e['id']}: Streben {(e.get('streben') or {}).get('anzahl')} aus {(e.get('streben') or {}).get('einig')}/{e.get('fotos_gut')} Fotos, Pfosten {(e.get('pfosten') or {}).get('anzahl')}")
    print("->", aus); return 0 if ok else 3


if __name__ == "__main__":
    sys.exit(main())
