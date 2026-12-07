#!/usr/bin/env python3
"""fassade_fein.py <ortho-ordner> [--nur f02,e17] [--k 6] - FEINES, nahtfreies Fassadenbild aus den Einzelfoto-Orthos (fassade_ortho.py --einzeln --zelle 0.01).

Warum (Nutzer 15.11.2026: Sechseck-Verglasung am Kaufhaus, Steinrelief-Details an Martins-/Schwabentor): bei 1 cm Zelle zeigt die zellweise Mischung von
fassade_ortho Naehte und Geister - die Fotos liegen 0,1-1 m gegeneinander versetzt (Modellflaeche != echte Tiefe, Kamerareste). Ein EINZELNES entzerrtes
Foto ist in sich scharf. Verdecker (Baum, Mast, Schild, Passanten) werden OHNE Farbregel erkannt - Nutzer: "nicht Laub ausblenden, zu spezifisch; was ist bei
einem gruenen oder gelben Gebaeude?" Grundsatz: was VOR der Wand steht, wandert von Foto zu Foto (Parallaxe); die Wand selbst bleibt deckungsgleich.
  1. SIFT je Foto, Homographie + RANSAC zwischen allen Fotopaaren im Ortho-Raum. Eine Homographie passt nur auf die WANDEBENE - Merkmale auf dem Baum
     werden keine Inlier. Bezugsfoto = groesste Inlier-Summe zu den anderen (zeigt am meisten Wand, die auch andere sehen), nicht die groesste Bildflaeche.
  2. Alle Fotos mit >= 40 Inliern und Eckversatz <= 2 m auf das Bezugsfoto ziehen.
  3. Uebereinstimmung je Zelle: Median der ausgerichteten Fotos; ein Foto gilt an einer Stelle als VERDECKT, wenn es dort grossflaechig vom Median abweicht
     (geglaettete Farbdifferenz > --abw). Verdeckte Stellen zaehlen als nicht gesehen. Ergebnis = Median der nicht verdeckten Fotos (>= 3), sonst das beste nicht verdeckte.
     Wo nur EIN Foto hinsieht, laesst sich nichts pruefen - die Stelle bleibt wie fotografiert und steht als 'ungeprueft' in abdeckung_<id>_fein.png (grau).
Ausgabe ortho_<id>_fein.png, abdeckung_<id>_fein.png (weiss = >= 3 Fotos einig, grau = 1-2 Fotos, schwarz = nichts), Bericht fein.json.
Massstab und Lage = Bezugsfoto auf der Modellebene; das Bild ist fuer MUSTER und Kanten, Masse weiter ueber foto_mass.py.
NACHTRAG 17.11.2026 (Feinausrichtung, Option --fein_ausrichten 1, Standard aus): nach der Homographie je Foto ein glattes Verschiebungsfeld gegen den Median der
ANDEREN Fotos (tools/wand_feinausrichtung.py: starrer Versatz bis 15 cm, dann NCC-Blockmatching +-5 cm mit Vorwaerts-Rueckwaerts-Probe, Gauss-Glaettung 30 cm,
Foto ohne Belege < 10 % bleibt unveraendert). Kaufhaus f06 (Putz + Erker, Fotos verschiedener Jahre): nur 2-6 % vertraut -> Bild unveraendert (kein Schaden, kein Gewinn).
--aus <ordner> schreibt die Ergebnisse woanders hin (Test, ohne den Bestand zu ueberschreiben).
"""
import sys, os, json, argparse, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import nanmedian_gpu as NG
import wandbild_daten as WD


LUECKE_MIN_M2 = 1.0     # Abdeckungsfoto: muss mindestens so viel Wand zeigen, die kein gewaehltes Foto zeigt (1 m2 = ein Fenster/Schlitz samt Umfeld)


def fotos_waehlen(fotos, maske, k, zl, min_neu_m2=LUECKE_MIN_M2, max_n=None):
    """07.12.2026 (Sammel-Kurzkette 1207a, Bestand-Tor: oberes Westfenster f03 z 33,9-34,9 'fehlt'): bisher nur die k besten Fotos nach Flaeche x Guete.
    Seit ABW106 (Aufloesungsgrenze je Hoehenband) zeigen viele Einzelorthos nur Hoehenbaender; die k besten liessen dann ganze Wandstreifen schwarz
    (f03 oben: Daten 49 % -> 20 %, weil EIN Foto nach Punktgleichstand aus den k fiel) und schlitze_wandbild fand das Fenster dort nicht. Jetzt: die k besten
    (Bezug-Wahl wie bisher) PLUS in Rangfolge jedes weitere Foto, das >= min_neu_m2 Wand zeigt, die noch kein gewaehltes Foto zeigt (Abdeckungsfoto), bis max_n
    (Standard 2k). maske(nr) -> bool-Datenmaske (beliebige Verkleinerung, zl_m = Zellgroesse der Maske). Rueckgabe [(nr, rolle_k)] mit rolle_k 'rang'|'luecke'.
    Test tools/test_fassade_fein_mischrand.py (D)."""
    max_n = max_n or 2 * k
    rang = sorted(fotos.items(), key=lambda kv: -kv[1]["zellen"] * kv[1]["guete_median"]); wahl = []; U = None
    for i, (nr, _) in enumerate(rang):
        if len(wahl) >= max_n: break
        m = maske(nr)
        if m is None: continue
        if U is None: U = np.zeros_like(m)
        if len(wahl) < k: wahl.append((nr, "rang")); U |= m; continue
        if (m & ~U).sum() * zl * zl >= min_neu_m2: wahl.append((nr, "luecke")); U |= m
    return wahl


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ortho"); ap.add_argument("--nur"); ap.add_argument("--k", type=int, default=6); ap.add_argument("--abw", type=float, default=38.0)
    ap.add_argument("--fein_ausrichten", type=int, default=0, help="1 = nach der Homographie Feinausrichtung je Foto gegen den Median der anderen (wand_feinausrichtung.py)")
    ap.add_argument("--fa_max", type=float, default=0.05); ap.add_argument("--fa_glatt", type=float, default=0.30); ap.add_argument("--fa_min_ncc", type=float, default=0.5); ap.add_argument("--gpu_mb", type=int, default=1500)
    ap.add_argument("--aus", default=None, help="Ausgabeordner (Standard: Ortho-Ordner)"); a = ap.parse_args(); aus_d = a.aus or a.ortho; os.makedirs(aus_d, exist_ok=True)
    FA = json.load(open(os.path.join(a.ortho, "fassaden.json")))["fassaden"]; bericht = {}; sift = cv2.SIFT_create(8000); bf = cv2.BFMatcher()
    for F in FA:
        fid = F.get("id"); ed = os.path.join(a.ortho, f"ortho_{fid}_einzeln")
        if (a.nur and fid not in a.nur.split(",")) or not os.path.isdir(ed) or not F.get("fotos"): continue
        def _maske(nr):
            x = cv2.imread(os.path.join(ed, nr + ".png"), cv2.IMREAD_REDUCED_COLOR_4)
            return None if x is None else WD.hat_daten(x)
        rang = fotos_waehlen(F["fotos"], _maske, a.k, F["raster"]["zelle"] * 4); B = []
        for nr, rk in rang:
            im = cv2.imread(os.path.join(ed, nr + ".png"))
            if im is None: continue
            m = (im.sum(2) > 0).astype(np.uint8) * 255; kp, de = sift.detectAndCompute(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.erode(m, np.ones((9, 9), np.uint8))); B.append(dict(nr=nr, im=im, kp=kp, de=de, luecke=rk == "luecke"))
        if not B: continue
        H_, W_ = B[0]["im"].shape[:2]; zl = F["raster"]["zelle"]; n = len(B); HM = {}; INL = np.zeros((n, n), int); ecken = np.float32([[0, 0], [W_, 0], [W_, H_], [0, H_]]).reshape(-1, 1, 2)
        for i in range(n):                                                 # Homographie j -> i fuer alle Paare
            for j in range(n):
                if i == j or B[i].get("luecke") or B[i]["de"] is None or B[j]["de"] is None or len(B[j]["kp"]) < 50 or len(B[i]["kp"]) < 50: continue
                mm = bf.knnMatch(B[j]["de"], B[i]["de"], k=2); gut = [p for p, q in (x for x in mm if len(x) == 2) if p.distance < 0.75 * q.distance]
                if len(gut) < 40: continue
                src = np.float32([B[j]["kp"][p.queryIdx].pt for p in gut]); dst = np.float32([B[i]["kp"][p.trainIdx].pt for p in gut]); Hm, inl = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
                if Hm is None or inl is None or int(inl.sum()) < 40: continue
                vers = float(np.abs(cv2.perspectiveTransform(ecken, Hm) - ecken).max()) * zl
                if vers > 2.0: continue
                sel = inl.ravel() > 0; HM[(i, j)] = (Hm, int(inl.sum()), vers, float(np.linalg.norm(cv2.perspectiveTransform(src[sel].reshape(-1, 1, 2), Hm).reshape(-1, 2) - src[sel], axis=1).mean()) * zl); INL[i, j] = int(inl.sum())
        rg = np.array([not x.get("luecke") for x in B]); INLr = INL[:, rg]                # Bezug nur nach den Rang-Fotos (wie vor den Abdeckungsfotos)
        ref = int(np.argmax(INLr.sum(1))) if INLr.sum() > 0 else 0; stapel = [B[ref]["im"]]; innen = [B[ref]["im"].sum(2) > 0]; info = [dict(foto=B[ref]["nr"], rolle="bezug", inlier_summe=int(INL[ref].sum()))]
        for j in range(n):
            if j == ref: continue
            if (ref, j) not in HM and B[j].get("luecke"):
                # Abdeckungsfoto ohne Ueberlappung mit dem Bezug: das Einzelortho liegt schon im Weltraster (Restversatz der Einzelorthos untereinander 1-6 cm,
                # gemessen 07.12. f01/f03) -> unveraendert in den Stapel (Median/Rueckfall wie jedes Foto); vorher fiel es still weg, der Streifen blieb schwarz
                stapel.append(B[j]["im"]); innen.append(WD.hat_daten(B[j]["im"])); info.append(dict(foto=B[j]["nr"], rolle="luecke_weltraster")); continue
            if (ref, j) not in HM: info.append(dict(foto=B[j]["nr"], rolle="verworfen", grund="keine sichere Homographie zum Bezug")); continue
            Hm, ni, vers, mv = HM[(ref, j)]; stapel.append(cv2.warpPerspective(B[j]["im"], Hm, (W_, H_), flags=cv2.INTER_LINEAR)); innen.append(cv2.warpPerspective((B[j]["im"].sum(2) > 0).astype(np.float32), Hm, (W_, H_), flags=cv2.INTER_LINEAR) >= 0.999)   # ganz im Foto (kein Mischrand mit Schwarz)
            info.append(dict(foto=B[j]["nr"], rolle="ausgerichtet", inlier=ni, eckversatz_m=round(vers, 2), mittel_versatz_m=round(mv, 3)))
        fa = None
        if a.fein_ausrichten and len(stapel) >= 3:                         # Feinausrichtung: Restversatz der Homographie (Kamerareste, Flaeche != Tiefe) per glattem Feld
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import wand_feinausrichtung as WF
            mk = [cv2.erode((x.sum(2) > 0).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) for x in stapel]; s0, _ = WF.schaerfe(stapel, mk)
            stapel, mk, _, fa = WF.fein_ausrichten(stapel, mk, zl, max_m=a.fa_max, glatt_m=a.fa_glatt, min_ncc=a.fa_min_ncc, gpu_mb=a.gpu_mb); stapel = [np.where(m_[..., None], x, 0).astype(np.uint8) for x, m_ in zip(stapel, mk)]; innen = [i_ & m_ for i_, m_ in zip(innen, mk)]
            s1, _ = WF.schaerfe(stapel, mk); fa["schaerfe_median_wandbild"] = [s0, s1]; print(f"  Schaerfe Median-Wandbild {s0:.0f} -> {s1:.0f}")
        # 06.12.2026 TOR104 (main1206d West f03 Lichtschlitz fehlte): der Mischrand eines ausgerichteten Fotos (warpPerspective INTER_LINEAR: halb Foto, halb Schwarz)
        # ist KEIN Datenpixel - vorher zaehlte Summe > 0, und wo kein anderes Foto hinsah (Datenraender der Einzelorthos an Bandgrenzen, ABW106), lag eine 1 Zelle hohe
        # dunkle Linie quer ueber der Wand (schlitze_wandbild: Schlitz + Linie = 'zu gross'). Test tools/test_fassade_fein_mischrand.py.
        S = np.stack(stapel).astype(np.float32); gueltig = (S.sum(3) > 0) & np.stack(innen)
        def median(S, g):
            T = S.copy(); T[~g] = np.nan                                   # 05.12.2026 LZ1: nanmedian ueber den Stapel auf der GPU (tools/nanmedian_gpu.py, bitgleich; 72 von 100 s CPU, RCPARK_NANMEDIAN_GPU=0 = numpy)
            return NG.nanmedian0(T)
        med = median(S, gueltig); n_s = gueltig.sum(0); verdeckt = np.zeros_like(gueltig); kern = max(5, int(0.12 / zl) | 1)
        for i in range(len(stapel)):                                       # Verdecker: grossflaechige Abweichung vom Median, nur wo >= 3 Fotos pruefen koennen
            d = np.abs(S[i] - np.nan_to_num(med)).max(2); d[~gueltig[i] | (n_s < 3)] = 0; d = cv2.blur(d, (kern, kern)); v = (d > a.abw).astype(np.uint8)
            v = cv2.dilate(cv2.morphologyEx(v, cv2.MORPH_OPEN, np.ones((kern, kern), np.uint8)), np.ones((2 * kern + 1, 2 * kern + 1), np.uint8)).astype(bool); verdeckt[i] = v & gueltig[i]
        g2 = gueltig & ~verdeckt; med2 = median(S, g2); n2 = g2.sum(0); erst = np.zeros((H_, W_, 3), np.float32); belegt = np.zeros((H_, W_), bool)
        for g_ in (g2, gueltig):                                           # Rueckfall: bestes nicht verdecktes Foto, dann irgendeines
            for i in range(len(stapel)):
                nimm = g_[i] & ~belegt; erst[nimm] = S[i][nimm]; belegt |= g_[i]
        aus = WD.heben(np.where((n2 >= 3)[..., None], np.nan_to_num(med2), erst).astype(np.uint8), belegt & np.any(innen, 0))   # 06.12.2026 ABW105: dunkles Loch != 'kein Foto' (wandbild_daten.py)
        cv2.imwrite(os.path.join(aus_d, f"ortho_{fid}_fein.png"), aus)
        cv2.imwrite(os.path.join(aus_d, f"abdeckung_{fid}_fein.png"), np.where(n2 >= 3, 255, np.where(belegt, 110, 0)).astype(np.uint8))
        for k_, i_ in enumerate([x for x in info if x["rolle"] != "verworfen"]): i_["verdeckt_anteil"] = round(float(verdeckt[k_].sum()) / max(int(gueltig[k_].sum()), 1), 3)
        bericht[fid] = dict(fotos=info, feinausrichtung=fa, abdeckung=round(float(belegt.mean()), 3), einig_ab_3_fotos=round(float((n2 >= 3).mean()), 3), zelle=zl)
        print(f"{fid}: Bezug {B[ref]['nr'][-14:]} (Inlier-Summe {int(INL[ref].sum())}), " + ", ".join(f"{i_['foto'][-10:]} " + (f"{i_['inlier']} Inl. {i_['mittel_versatz_m']*100:.0f} cm verdeckt {i_['verdeckt_anteil']:.0%}" if i_["rolle"] == "ausgerichtet" else "verworfen") for i_ in info[1:]) + f"; Bezug verdeckt {info[0]['verdeckt_anteil']:.0%}; einig (>= 3 Fotos) {(n2 >= 3).mean():.0%}, Abdeckung {belegt.mean():.0%}")
    json.dump(bericht, open(os.path.join(aus_d, "fein.json"), "w"), indent=1); return 0


if __name__ == "__main__":
    sys.exit(main())
